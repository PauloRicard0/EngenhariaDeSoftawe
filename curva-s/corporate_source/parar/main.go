// Windows GUI launcher. No terminal window; process and logs remain available to administrators.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"unsafe"
)

const createNoWindow = 0x08000000

func message(text string) {
	title, _ := syscall.UTF16PtrFromString("PCM Maity — Encerramento")
	msg, _ := syscall.UTF16PtrFromString(text)
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(msg)), uintptr(unsafe.Pointer(title)), 0x10)
}
func main() {
	exe, e := os.Executable()
	if e != nil {
		message(e.Error())
		return
	}
	root := filepath.Dir(exe)
	script := filepath.Join(root, "pcm_parar.py")
	if _, e = os.Stat(script); e != nil {
		message("Arquivo pcm_parar.py ausente. Extraia o complemento na pasta curva-s.")
		return
	}
	local := os.Getenv("LOCALAPPDATA")
	if local == "" {
		message("LOCALAPPDATA não encontrado.")
		return
	}
	folder := filepath.Join(local, "PCM-Maity", "logs")
	if e = os.MkdirAll(folder, 0700); e != nil {
		message(e.Error())
		return
	}
	logpath := filepath.Join(folder, "parar-launcher.log")
	if st, e := os.Stat(logpath); e == nil && st.Size() > 2*1024*1024 {
		_ = os.Remove(logpath + ".1")
		_ = os.Rename(logpath, logpath+".1")
	}
	log, e := os.OpenFile(logpath, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if e != nil {
		message(e.Error())
		return
	}
	defer log.Close()
	var last error
	for _, name := range []string{"py.exe", "python.exe"} {
		p, e := exec.LookPath(name)
		if e != nil {
			last = e
			continue
		}
		prefix := []string{}
		if name == "py.exe" {
			prefix = append(prefix, "-3")
		}
		check := exec.Command(p, append(append([]string{}, prefix...), "-c", "import sys; sys.exit(sys.version_info < (3,11))")...)
		check.SysProcAttr = &syscall.SysProcAttr{CreationFlags: createNoWindow}
		check.Stdout = log
		check.Stderr = log
		if e = check.Run(); e != nil {
			last = e
			continue
		}
		argv := append(prefix, script)
		cmd := exec.Command(p, argv...)
		cmd.Dir = root
		cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: createNoWindow}
		cmd.Stdout = log
		cmd.Stderr = log
		cmd.Env = append(os.Environ(), "PYTHONUTF8=1")
		fmt.Fprintln(log, "PCM | Encerramento do servidor")
		if e = cmd.Run(); e != nil {
			fmt.Fprintln(log, e)
			message("Falha ao iniciar o encerramento. Consulte: " + logpath)
		}
		return
	}
	fmt.Fprintln(log, last)
	message("Python 3.11+ não localizado. Consulte: " + logpath)
}
