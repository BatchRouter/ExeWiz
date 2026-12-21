// Standalone feasibility probe. Only the reviewed, embedded source fixture can run.
// The experimental format is deliberately separate from production ExeWiz.
package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"debug/elf"
	"debug/macho"
	"debug/pe"
	_ "embed"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

//go:embed fixture/main.go
var source []byte

const manifest = `{"format":"ewz-source-experiment-1","language":"go","entry":"main.go"}`

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func pack() []byte {
	var buf bytes.Buffer
	w := zip.NewWriter(&buf)
	for _, item := range []struct {
		name string
		data []byte
	}{
		{"manifest.json", []byte(manifest)}, {"main.go", bytes.ReplaceAll(source, []byte("\r\n"), []byte("\n"))},
	} {
		f, err := w.CreateHeader(&zip.FileHeader{Name: item.name, Method: zip.Store})
		check(err)
		_, err = f.Write(item.data)
		check(err)
	}
	check(w.Close())
	return buf.Bytes()
}

func unpack(data []byte, dir string) error {
	// Pin the entire archive to this experiment. No external project, build
	// recipe, packed toolchain or downloaded code can supply the program.
	if !bytes.Equal(data, pack()) {
		return fmt.Errorf("unrecognized fixture")
	}
	z, err := zip.NewReader(bytes.NewReader(data), int64(len(data)))
	if err != nil {
		return err
	}
	f, err := z.Open("main.go")
	if err != nil {
		return err
	}
	defer f.Close()
	code, err := io.ReadAll(f)
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(dir, "main.go"), code, 0600)
}

func verify(file, system, cpu string) (string, error) {
	switch system {
	case "linux":
		f, err := elf.Open(file)
		if err != nil {
			return "", err
		}
		defer f.Close()
		if f.Machine == map[string]elf.Machine{"amd64": elf.EM_X86_64, "arm64": elf.EM_AARCH64}[cpu] && f.Class == elf.ELFCLASS64 {
			return "ELF64", nil
		}
	case "darwin":
		f, err := macho.Open(file)
		if err != nil {
			return "", err
		}
		defer f.Close()
		if f.Cpu == map[string]macho.Cpu{"amd64": macho.CpuAmd64, "arm64": macho.CpuArm64}[cpu] && f.Type == macho.TypeExec {
			return "Mach-O", nil
		}
	case "windows":
		f, err := pe.Open(file)
		if err != nil {
			return "", err
		}
		defer f.Close()
		if f.Machine == map[string]uint16{"amd64": pe.IMAGE_FILE_MACHINE_AMD64, "arm64": pe.IMAGE_FILE_MACHINE_ARM64}[cpu] {
			return "PE", nil
		}
	}
	return "", fmt.Errorf("unexpected native header for %s/%s", system, cpu)
}

type result struct {
	Target   string
	Format   string
	Bytes    int
	BuildMS  int64
	Executed bool
	Output   string `json:",omitempty"`
}

func main() {
	all := flag.Bool("all", false, "cross-build and inspect the other five targets too")
	flag.Parse()
	dir, err := os.MkdirTemp("", "ewz-native-")
	check(err)
	defer os.RemoveAll(dir)
	path := filepath.Join(dir, "Example.ewz")
	check(os.WriteFile(path, pack(), 0600))
	data, err := os.ReadFile(path)
	check(err)
	tampered := bytes.Clone(data)
	tampered[len(tampered)/2] ^= 1
	if unpack(tampered, dir) == nil {
		panic("modified input accepted")
	}
	check(unpack(data, dir))
	host := runtime.GOOS + "/" + runtime.GOARCH
	if expected := os.Getenv("EXPECTED_HOST"); expected != "" && host != expected {
		panic("wrong native toolchain for " + expected)
	}
	const digest = "183fecfe277a19f1e02405d2082d720921062e4c5855d5225e734fa431bdf9a2"
	if fmt.Sprintf("%x", sha256.Sum256(data)) != digest {
		panic("package differs from the reference input")
	}
	results := []result{}
	for _, system := range []string{"linux", "windows", "darwin"} {
		for _, cpu := range []string{"amd64", "arm64"} {
			target := system + "/" + cpu
			if !*all && target != host {
				continue
			}
			name := filepath.Join(dir, system+"-"+cpu)
			if system == "windows" {
				name += ".exe"
			}
			cmd := exec.Command("go", "build", "-trimpath", "-buildvcs=false", "-o", name, "main.go")
			cmd.Dir, cmd.Stderr = dir, os.Stderr
			cmd.Env = append(os.Environ(), "GOOS="+system, "GOARCH="+cpu, "CGO_ENABLED=0",
				"GOENV=off", "GOWORK=off", "GOFLAGS=", "GO111MODULE=off", "GOPROXY=off", "GOTOOLCHAIN=local", "GOTELEMETRY=off")
			start := time.Now()
			check(cmd.Run())
			ms := time.Since(start).Milliseconds()
			format, err := verify(name, system, cpu)
			check(err)
			binary, err := os.ReadFile(name)
			check(err)
			r := result{Target: target, Format: format, Bytes: len(binary), BuildMS: ms}
			if host == target {
				run := exec.Command(name, "literal argument")
				run.Stdin = strings.NewReader("native input")
				out, err := run.Output()
				check(err)
				if string(out) != host+" literal argument native input\n" {
					panic("unexpected command output")
				}
				r.Output, r.Executed = strings.TrimSpace(string(out)), true
			}
			results = append(results, r)
		}
	}
	if len(results) == 0 {
		panic("unsupported host")
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	check(enc.Encode(map[string]any{"host": host, "compiler": runtime.Version(), "package_sha256": fmt.Sprintf("%x", sha256.Sum256(data)), "package_bytes": len(data), "targets": results}))
}
