package main

import (
	"bufio"
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/pem"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"
	"unicode/utf16"
)

const prefix = "PCM-Teste-Rede-"
const port = 8081

var reader = bufio.NewReader(os.Stdin)

func ask(s string) string { fmt.Print(s); v, _ := reader.ReadString('\n'); return strings.TrimSpace(v) }
func psPath() string {
	root := os.Getenv("SystemRoot")
	if root == "" {
		root = `C:\Windows`
	}
	return filepath.Join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
}
func enc(s string) string {
	u := utf16.Encode([]rune(s))
	b := make([]byte, len(u)*2)
	for i, v := range u {
		binary.LittleEndian.PutUint16(b[i*2:], v)
	}
	return base64.StdEncoding.EncodeToString(b)
}
func quote(s string) string { return "'" + strings.ReplaceAll(s, "'", "''") + "'" }
func ps(s string) ([]byte, error) {
	return exec.Command(psPath(), "-NoProfile", "-NonInteractive", "-EncodedCommand", enc(s)).CombinedOutput()
}
func elevated(s string) error {
	inner := "$ErrorActionPreference='Stop'; try { " + s + "; exit 0 } catch { Write-Error $_; exit 1 }"
	outer := "$ErrorActionPreference='Stop'; try { $p=Start-Process -FilePath " + quote(psPath()) + " -ArgumentList '-NoProfile -NonInteractive -EncodedCommand " + enc(inner) + "' -Verb RunAs -Wait -PassThru; exit $p.ExitCode } catch { Write-Error $_; exit 1 }"
	o, e := ps(outer)
	if e != nil {
		return fmt.Errorf("permissao administrativa negada ou falha do firewall: %s (%w)", strings.TrimSpace(string(o)), e)
	}
	return nil
}
func isPrivateV4(s string) bool {
	ip := net.ParseIP(s)
	return ip != nil && ip.To4() != nil && ip.IsPrivate()
}

type privateNetwork struct {
	IP     string
	Prefix int
	Index  int
	Subnet string
}

func network(ip string, bits, index int) (privateNetwork, error) {
	if !isPrivateV4(ip) || bits < 8 || bits > 30 || index < 1 {
		return privateNetwork{}, fmt.Errorf("rede privada invalida ou prefixo nao suportado")
	}
	mask := net.CIDRMask(bits, 32)
	subnet := (&net.IPNet{IP: net.ParseIP(ip).To4().Mask(mask), Mask: mask}).String()
	// A rede completa, e nao apenas o IP, deve estar dentro de RFC1918.
	_, n, _ := net.ParseCIDR(subnet)
	allowed := false
	for _, cidr := range []string{"10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"} {
		_, private, _ := net.ParseCIDR(cidr)
		pbits, _ := private.Mask.Size()
		if bits >= pbits && private.Contains(n.IP) {
			allowed = true
		}
	}
	if !allowed {
		return privateNetwork{}, fmt.Errorf("sub-rede fora do escopo privado")
	}
	return privateNetwork{ip, bits, index, subnet}, nil
}
func addresses() ([]privateNetwork, error) {
	s := `$ErrorActionPreference='Stop'; $ids=@(Get-NetConnectionProfile | Where-Object {$_.NetworkCategory -eq 'Private'} | Select-Object -ExpandProperty InterfaceIndex); Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$ids -contains $_.InterfaceIndex -and $_.AddressState -eq 'Preferred'} | ForEach-Object { '{0}|{1}|{2}' -f $_.IPAddress,$_.PrefixLength,$_.InterfaceIndex }`
	o, e := ps(s)
	if e != nil {
		return nil, fmt.Errorf("nao foi possivel identificar as redes privadas: %s", o)
	}
	var a []privateNetwork
	seen := map[string]bool{}
	for _, line := range strings.Fields(string(o)) {
		fields := strings.Split(line, "|")
		if len(fields) != 3 {
			continue
		}
		bits, e1 := strconv.Atoi(fields[1])
		index, e2 := strconv.Atoi(fields[2])
		if e1 != nil || e2 != nil {
			continue
		}
		n, err := network(fields[0], bits, index)
		if err == nil && !seen[line] {
			a = append(a, n)
			seen[line] = true
		}
	}
	sort.Slice(a, func(i, j int) bool { return a[i].IP < a[j].IP })
	return a, nil
}
func localAddress(ip string) bool {
	addresses, err := net.InterfaceAddrs()
	if err != nil {
		return false
	}
	for _, a := range addresses {
		if n, ok := a.(*net.IPNet); ok && n.IP.Equal(net.ParseIP(ip)) {
			return true
		}
	}
	return false
}
func corporateDNS(host, ip string) error {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	ips, err := net.DefaultResolver.LookupIPAddr(ctx, host)
	if err != nil {
		return fmt.Errorf("DNS nao resolve: %w", err)
	}
	if len(ips) == 0 {
		return fmt.Errorf("DNS sem enderecos")
	}
	for _, a := range ips {
		if !a.IP.Equal(net.ParseIP(ip)) {
			return fmt.Errorf("DNS %s resolve tambem para %s, diferente do IPv4 selecionado %s; solicite ajuste a TI", host, a.IP, ip)
		}
	}
	return nil
}
func adminToken() (bool, error) {
	o, e := ps(`$ErrorActionPreference='Stop'; $principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()); $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)`)
	if e != nil {
		return false, fmt.Errorf("nao foi possivel verificar o token Windows: %w", e)
	}
	switch strings.TrimSpace(string(o)) {
	case "True":
		return true, nil
	case "False":
		return false, nil
	}
	return false, fmt.Errorf("token Windows indeterminado")
}
func protectDirectory(path string) error {
	// ACL explicita: conta que executa o PCM e SYSTEM. Nao herdar permissoes da pasta pai.
	script := `$ErrorActionPreference='Stop'; $path=` + quote(path) + `; $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User; $system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18'); $acl=[Security.AccessControl.DirectorySecurity]::new(); $acl.SetAccessRuleProtection($true,$false); $acl.SetOwner($sid); foreach($s in @($sid,$system)){ $rule=[Security.AccessControl.FileSystemAccessRule]::new($s,'FullControl','ContainerInherit,ObjectInherit','None','Allow'); $acl.AddAccessRule($rule) }; Set-Acl -LiteralPath $path -AclObject $acl`
	o, e := ps(script)
	if e != nil {
		return fmt.Errorf("nao foi possivel proteger pasta de teste: %s (%w)", o, e)
	}
	return nil
}
func findPython() (string, error) {
	for _, name := range []string{"py.exe", "python.exe", "python3.exe"} {
		p, e := exec.LookPath(name)
		if e != nil {
			continue
		}
		args := []string{}
		if name == "py.exe" {
			args = append(args, "-3")
		}
		args = append(args, "-c", "import sys; assert sys.version_info >= (3,11); print(sys.executable)")
		ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
		out, e := exec.CommandContext(ctx, p, args...).Output()
		cancel()
		if e == nil {
			p = strings.TrimSpace(string(out))
			if filepath.IsAbs(p) {
				if _, e = os.Stat(p); e == nil {
					return p, nil
				}
			}
		}
	}
	return "", fmt.Errorf("Python 3.11 ou superior nao encontrado. Instale-o e tente novamente")
}
func generateCert(dir, ip string) (cert, key, fp string, err error) {
	k, e := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if e != nil {
		return "", "", "", e
	}
	serial, e := rand.Int(rand.Reader, new(big.Int).Lsh(big.NewInt(1), 128))
	if e != nil {
		return "", "", "", e
	}
	if serial.Sign() == 0 {
		serial.SetInt64(1)
	}
	t := &x509.Certificate{SerialNumber: serial, Subject: pkix.Name{CommonName: "PCM Teste Local " + ip}, NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(24 * time.Hour), KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}, BasicConstraintsValid: true, IPAddresses: []net.IP{net.ParseIP(ip)}, DNSNames: []string{"localhost"}}
	der, e := x509.CreateCertificate(rand.Reader, t, t, &k.PublicKey, k)
	if e != nil {
		return "", "", "", e
	}
	kb, e := x509.MarshalPKCS8PrivateKey(k)
	if e != nil {
		return "", "", "", e
	}
	cert = filepath.Join(dir, "cert.pem")
	key = filepath.Join(dir, "key.pem")
	if e = os.WriteFile(cert, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), 0600); e != nil {
		return "", "", "", e
	}
	if e = os.WriteFile(key, pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: kb}), 0600); e != nil {
		return "", "", "", e
	}
	h := sha256.Sum256(der)
	return cert, key, strings.ToUpper(hex.EncodeToString(h[:])), nil
}
func runPython(p, dir string, args ...string) error {
	c := exec.Command(p, args...)
	c.Dir = dir
	c.Stdin = os.Stdin
	c.Stdout = os.Stdout
	c.Stderr = os.Stderr
	return c.Run()
}
func ruleAdd(name string, n privateNetwork, python string) string {
	// Revalidar a interface no processo elevado, sem alterar seu perfil.
	return "$idx=" + strconv.Itoa(n.Index) + "; $ip=" + quote(n.IP) + "; $bits=" + strconv.Itoa(n.Prefix) + `; $profile=Get-NetConnectionProfile -InterfaceIndex $idx; if($profile.NetworkCategory -ne 'Private'){throw 'Interface nao esta no perfil Private'}; $addr=Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 | Where-Object {$_.IPAddress -eq $ip -and $_.PrefixLength -eq $bits -and $_.AddressState -eq 'Preferred'}; if(-not $addr){throw 'Endereco mudou; reinicie a homologacao'}; $fw=Get-NetFirewallProfile -Name Private -PolicyStore ActiveStore; if(-not $fw.Enabled -or $fw.AllowLocalFirewallRules -eq 'False'){throw 'Firewall privado desativado ou regras locais bloqueadas por politica de TI'}; ` +
		"New-NetFirewallRule -Name " + quote(name) + " -DisplayName " + quote(name) + " -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8081 -LocalAddress $ip -RemoteAddress " + quote(n.Subnet) + " -InterfaceAlias $profile.InterfaceAlias -Profile Private -EdgeTraversalPolicy Block -Program " + quote(python) + " | Out-Null"
}
func ruleRemove(name string) string {
	return "Get-NetFirewallRule -Name " + quote(name) + " -ErrorAction SilentlyContinue | Remove-NetFirewallRule"
}
func taskRemove(name string) string {
	return "Get-ScheduledTask -TaskName " + quote(name) + " -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false"
}
func cleanup(name string) string { return ruleRemove(name) + "; " + taskRemove(name) }
func leaseAdd(name string, n privateNetwork, python string) string {
	// O agendamento executa apenas um comando fixo de remocao de uma regra identificada aleatoriamente.
	// Nenhum arquivo do projeto e executado como SYSTEM. Registrar a limpeza ANTES de abrir a porta.
	expire := "$ErrorActionPreference='Stop'; " + cleanup(name)
	return `$action=New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') -Argument ` + quote("-NoProfile -NonInteractive -EncodedCommand "+enc(expire)) + `; $trigger=@((New-ScheduledTaskTrigger -Once -At ((Get-Date).AddHours(24))),(New-ScheduledTaskTrigger -AtStartup)); $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; ` +
		"Register-ScheduledTask -TaskName " + quote(name) + " -Action $action -Trigger $trigger -Settings $settings -User 'SYSTEM' -RunLevel Highest | Out-Null; try { " + ruleAdd(name, n, python) + " } catch { " + cleanup(name) + "; throw }"
}
func health(url, cert string, done <-chan struct{}) {
	var roots *x509.CertPool
	if cert != "" {
		b, e := os.ReadFile(cert)
		if e != nil {
			return
		}
		roots = x509.NewCertPool()
		if !roots.AppendCertsFromPEM(b) {
			return
		}
	}
	cl := &http.Client{Timeout: 2 * time.Second, Transport: &http.Transport{TLSClientConfig: &tls.Config{RootCAs: roots, MinVersion: tls.VersionTLS12}}}
	defer cl.CloseIdleConnections()
	for i := 0; i < 45; i++ {
		select {
		case <-done:
			return
		default:
		}
		r, e := cl.Get(url + "/healthz")
		if e == nil {
			body, _ := io.ReadAll(io.LimitReader(r.Body, 1024))
			r.Body.Close()
			if r.StatusCode == 200 && strings.Contains(string(body), "true") {
				fmt.Printf("\nSERVIDOR PRONTO: %s\nAbra esse endereco nos outros dispositivos.\n", url)
				_ = exec.Command("rundll32.exe", "url.dll,FileProtocolHandler", url).Start()
				return
			}
		}
		select {
		case <-done:
			return
		case <-time.After(time.Second):
		}
	}
	fmt.Println("\nNao foi possivel confirmar /healthz. Confira o log acima.")
}
func projectDir() (string, error) {
	e, err := os.Executable()
	if err != nil {
		return "", err
	}
	d := filepath.Dir(e)
	for _, p := range []string{d, filepath.Join(d, "curva-s")} {
		if st, e := os.Stat(filepath.Join(p, "app.py")); e == nil && !st.IsDir() {
			return p, nil
		}
	}
	return "", fmt.Errorf("coloque este executavel na pasta curva-s (ao lado de app.py) ou na pasta imediatamente acima")
}
func start() error {
	dir, e := projectDir()
	if e != nil {
		return e
	}
	admin, e := adminToken()
	if e != nil {
		return e
	}
	if admin {
		return fmt.Errorf("abra o EXE normalmente, sem Executar como administrador. O UAC sera solicitado apenas para a regra de rede; o servidor e o banco nao devem rodar elevados")
	}
	p, e := findPython()
	if e != nil {
		return e
	}
	if _, e = os.Stat(filepath.Join(dir, "pcm_homologacao.py")); e != nil {
		return fmt.Errorf("extraia tambem pcm_homologacao.py ao lado de app.py")
	}
	fmt.Println("HOMOLOGACAO COM COPIA DO BANCO REAL. Nao use dados corporativos fora do ambiente autorizado.")
	if ask("TI autorizou o teste, o computador, a rede e os dados? Digite AUTORIZADO: ") != "AUTORIZADO" {
		return nil
	}
	fmt.Println("1 - TESTE PRIVADO AUTOMATICO: deteccao de IP e sub-rede, HTTPS 24h, firewall com UAC\n2 - CORPORATIVO GERENCIADO: HTTPS confiavel, DNS e firewall da TI, sem UAC")
	mode := ask("Opcao: ")
	if mode != "1" && mode != "2" {
		return fmt.Errorf("opcao invalida")
	}
	var ip, host, cert, key, trustCert string
	var selected privateNetwork
	if mode == "1" {
		ips, e := addresses()
		if e != nil {
			return e
		}
		if len(ips) == 0 {
			return fmt.Errorf("nenhuma rede privada autorizada encontrada")
		}
		selected = ips[0]
		if len(ips) > 1 {
			for i, a := range ips {
				fmt.Printf("%d - %s | Sub-rede %s | Interface %d\n", i+1, a.IP, a.Subnet, a.Index)
			}
			n, e := strconv.Atoi(ask("IP: "))
			if e != nil || n < 1 || n > len(ips) {
				return fmt.Errorf("IP invalido")
			}
			selected = ips[n-1]
		}
		ip = selected.IP
		fmt.Printf("Rede selecionada: %s | Clientes permitidos: %s | TCP %d\n", ip, selected.Subnet, port)
		if strings.ToUpper(ask("Autorizar esta sub-rede de teste por ate 24h? [S/N]: ")) != "S" {
			return nil
		}
		host = ip
	} else {
		ip = ask("IPv4 local autorizado pela TI: ")
		if !isPrivateV4(ip) || !localAddress(ip) {
			return fmt.Errorf("informe IPv4 privado atribuido a este computador")
		}
		host = ask("Nome DNS ou IP do certificado autorizado: ")
		if host == "" || strings.ContainsAny(host, " /\\?#:@") {
			return fmt.Errorf("nome DNS invalido")
		}
		cert = strings.Trim(ask("Caminho do certificado PEM (com cadeia): "), `"`)
		key = strings.Trim(ask("Caminho da chave PEM: "), `"`)
		if !filepath.IsAbs(cert) || !filepath.IsAbs(key) {
			return fmt.Errorf("certificado e chave exigem caminhos absolutos")
		}
		if e = corporateDNS(host, ip); e != nil {
			return e
		}
		pair, e := tls.LoadX509KeyPair(cert, key)
		if e != nil {
			return e
		}
		leaf, e := x509.ParseCertificate(pair.Certificate[0])
		if e != nil {
			return e
		}
		if e = leaf.VerifyHostname(host); e != nil {
			return e
		}
		intermediates := x509.NewCertPool()
		for _, raw := range pair.Certificate[1:] {
			cc, err := x509.ParseCertificate(raw)
			if err != nil {
				return err
			}
			intermediates.AddCert(cc)
		}
		if _, e = leaf.Verify(x509.VerifyOptions{DNSName: host, Intermediates: intermediates}); e != nil {
			return fmt.Errorf("certificado nao confiavel no Windows: %w", e)
		}
		fmt.Printf("TLS validado: %s | Expira: %s\n", host, leaf.NotAfter.Local().Format(time.RFC3339))
		fmt.Println("Firewall e ACL da chave permanecem sob responsabilidade da TI; nenhum ajuste automatico neste modo.")
		if strings.ToUpper(ask("TI confirmou a ACL da chave, DNS e acesso TCP 8081 dos clientes autorizados? [S/N]: ")) != "S" {
			return nil
		}
	}
	url := fmt.Sprintf("https://%s:%d", host, port)
	l, e := net.Listen("tcp4", fmt.Sprintf("%s:%d", ip, port))
	if e != nil {
		return fmt.Errorf("porta 8081 indisponivel: %w", e)
	}
	l.Close()
	source := filepath.Join(dir, "dados", "oficina.sqlite3")
	custom := strings.Trim(ask("Banco de origem autorizado (ENTER = dados\\oficina.sqlite3): "), `"`)
	if custom != "" {
		source = custom
	}
	source, e = filepath.Abs(source)
	if e != nil {
		return e
	}
	dbdir := filepath.Join(dir, "dados_homologacao", time.Now().Format("20060102-150405.000"))
	db := filepath.Join(dbdir, "oficina.sqlite3")
	fmt.Println("Origem somente leitura:", source, "\nDestino:", db, "\nEncerre o PCM original ou utilize um backup aprovado. As alteracoes nao voltam para a producao.")
	if ask("Criar nova copia? [S/N]: ") != "S" {
		return nil
	}
	if e = os.MkdirAll(filepath.Dir(dbdir), 0700); e != nil {
		return e
	}
	if e = os.Mkdir(dbdir, 0700); e != nil {
		return e
	}
	if e = protectDirectory(dbdir); e != nil {
		return e
	}
	if e = runPython(p, dir, "pcm_homologacao.py", "prepare", source, db); e != nil {
		return e
	}
	if mode == "1" {
		tmp, e := os.MkdirTemp("", "pcm-homolog-")
		if e != nil {
			return e
		}
		defer os.RemoveAll(tmp)
		if e = protectDirectory(tmp); e != nil {
			return e
		}
		var fp string
		cert, key, fp, e = generateCert(tmp, ip)
		if e != nil {
			return e
		}
		trustCert = cert
		public, err := os.ReadFile(cert)
		if err != nil {
			return err
		}
		publicPath := filepath.Join(dbdir, "certificado-publico-teste.cer")
		block, _ := pem.Decode(public)
		if block == nil {
			return fmt.Errorf("certificado invalido")
		}
		if err = os.WriteFile(publicPath, block.Bytes, 0600); err != nil {
			return err
		}
		fmt.Println("Certificado publico para os clientes (sem chave privada):", publicPath)
		fmt.Println("Certificado de teste SHA-256:", fp, "\nValidade: 24 horas. Confirme a identidade antes de aceitar aviso. Nao exponha a internet.")
		random := make([]byte, 8)
		if _, e = rand.Read(random); e != nil {
			return e
		}
		name := prefix + hex.EncodeToString(random)
		fmt.Println("Solicitando UAC apenas para criar regra restrita e tarefa de limpeza. Servidor permanece sem elevacao.")
		if e = elevated(leaseAdd(name, selected, p)); e != nil {
			return e
		}
		fmt.Println("Regra temporaria:", name, "| limpeza automatica em 24h ou ao reiniciar o Windows.")
		defer func() {
			fmt.Println("Solicitando UAC para remover imediatamente a regra de teste.")
			if e := elevated(cleanup(name)); e != nil {
				fmt.Println("Regra nao removida: use a limpeza do firewall apos encerrar todos os testes.")
			}
		}()
	}
	c := exec.Command(p, "pcm_homologacao.py", "serve", db, ip, strconv.Itoa(port), cert, key)
	c.Dir = dir
	c.Stdout = os.Stdout
	c.Stderr = os.Stderr
	c.Stdin = os.Stdin
	sig := make(chan os.Signal, 2)
	signal.Notify(sig, os.Interrupt)
	defer signal.Stop(sig)
	if e = c.Start(); e != nil {
		return e
	}
	done := make(chan struct{})
	go health(url, trustCert, done)
	wait := make(chan error, 1)
	go func() { wait <- c.Wait() }()
	fmt.Println("Endereco:", url, "\nHOMOLOGACAO - e-mails bloqueados. Ctrl+C para encerrar.")
	select {
	case e = <-wait:
	case <-time.After(sessionLimit(mode)):
		fmt.Println("Sessao de teste expirada. Encerrando servidor.")
		_ = c.Process.Kill()
		e = <-wait
	case <-sig:
		select {
		case e = <-wait:
		case <-time.After(15 * time.Second):
			_ = c.Process.Kill()
			e = <-wait
		}
	}
	close(done)
	return e
}
func sessionLimit(mode string) time.Duration {
	if mode == "1" {
		return 24 * time.Hour
	}
	return time.Duration(1<<63 - 1)
}
func main() {
	fmt.Println("==========================================\n PCM MAITY | HOMOLOGACAO COM COPIA REAL\n==========================================")
	if len(os.Args) > 1 && os.Args[1] == "--limpar-firewall" {
		if strings.ToLower(ask("Fechou todos os testes PCM? Remover regras temporarias [S/N]: ")) == "s" {
			if e := elevated(cleanup(prefix + "*")); e != nil {
				fmt.Println(e)
			} else {
				fmt.Println("Limpeza concluida.")
			}
		}
	} else if e := start(); e != nil {
		fmt.Println("\nAviso:", e)
	}
	ask("\nPressione ENTER para fechar...")
}
