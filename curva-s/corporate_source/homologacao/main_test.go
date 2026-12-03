package main

import (
	"crypto/tls"
	"crypto/x509"
	"encoding/pem"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestCert(t *testing.T) {
	c, k, fp, e := generateCert(t.TempDir(), "127.0.0.1")
	if e != nil {
		t.Fatal(e)
	}
	pair, e := tls.LoadX509KeyPair(c, k)
	if e != nil {
		t.Fatal(e)
	}
	b, _ := os.ReadFile(c)
	block, _ := pem.Decode(b)
	cert, e := x509.ParseCertificate(block.Bytes)
	if e != nil {
		t.Fatal(e)
	}
	if len(fp) != 64 {
		t.Fatal(fp)
	}
	if e = cert.VerifyHostname("127.0.0.1"); e != nil {
		t.Fatal(e)
	}
	roots := x509.NewCertPool()
	roots.AppendCertsFromPEM(b)
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte(`{"ok":true}`)) }))
	server.TLS = &tls.Config{Certificates: []tls.Certificate{pair}}
	server.StartTLS()
	defer server.Close()
	client := &http.Client{Transport: &http.Transport{TLSClientConfig: &tls.Config{RootCAs: roots}}}
	res, e := client.Get(server.URL)
	if e != nil {
		t.Fatal(e)
	}
	res.Body.Close()
}
func TestFirewall(t *testing.T) {
	n, err := network("192.168.1.2", 24, 5)
	if err != nil {
		t.Fatal(err)
	}
	s := ruleAdd("PCM-Teste-Rede-123", n, `C:\a'b\python.exe`)
	for _, x := range []string{"-Profile Private", "-RemoteAddress '192.168.1.0/24'", "-LocalAddress $ip", "-InterfaceAlias $profile.InterfaceAlias", "-LocalPort 8081", `a''b`} {
		if !strings.Contains(s, x) {
			t.Fatal(x)
		}
	}
	if isPrivateV4("8.8.8.8") || isPrivateV4("169.254.1.2") || !isPrivateV4("192.168.0.2") {
		t.Fatal("IP filter")
	}
}

func TestNetworkScope(t *testing.T) {
	for _, x := range []struct {
		ip   string
		bits int
	}{{"192.168.1.2", 8}, {"172.16.1.2", 11}, {"10.1.2.3", 7}, {"8.8.8.8", 24}} {
		if _, e := network(x.ip, x.bits, 2); e == nil {
			t.Fatal(x)
		}
	}
	n, e := network("172.20.1.7", 20, 9)
	if e != nil || n.Subnet != "172.20.0.0/20" {
		t.Fatal(n, e)
	}
}
func TestLease(t *testing.T) {
	n, _ := network("192.168.3.4", 24, 7)
	s := leaseAdd("PCM-Teste-Rede-abcd", n, `C:\Python\python.exe`)
	for _, x := range []string{"Register-ScheduledTask", "-RunLevel Highest", "AddHours(24)", "-AtStartup", "-StartWhenAvailable", "New-NetFirewallRule", "catch", "Unregister-ScheduledTask"} {
		if !strings.Contains(s, x) {
			t.Fatal(x)
		}
	}
	if strings.Index(s, "Register-ScheduledTask") > strings.Index(s, "New-NetFirewallRule") {
		t.Fatal("cleanup must be registered first")
	}
}
