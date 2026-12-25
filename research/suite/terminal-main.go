// A double-click entry for historical releases that only published a CLI.
// It invokes a fixed sibling executable. User arguments never go to a shell.
package main

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
)

func launch(path string, args ...string) error {
	cmd := exec.Command(path, args...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	return cmd.Run()
}

func console(program string, in io.Reader, out io.Writer, run func(string, ...string) error) error {
	fmt.Fprintln(out, "Wiz terminal  •  Archived release")
	if err := run(program, "--help"); err != nil {
		fmt.Fprintln(out, err)
	}
	input := bufio.NewScanner(in)
	for {
		fmt.Fprintln(out, "\nEnter one argument per line. Spaces are literal. A blank line ends the list.")
		fmt.Fprintln(out, "Press Enter with no arguments to close.")
		var args []string
		for {
			fmt.Fprintf(out, "Argument %d > ", len(args)+1)
			if !input.Scan() {
				return input.Err()
			}
			if input.Text() == "" {
				break
			}
			args = append(args, input.Text())
		}
		if len(args) == 0 {
			return nil
		}
		fmt.Fprintf(out, "Run this tool with %q? [y/N] ", args)
		if !input.Scan() {
			return input.Err()
		}
		if strings.EqualFold(input.Text(), "y") {
			if err := run(program, args...); err != nil {
				fmt.Fprintln(out, err)
			}
		}
	}
}

func start() error {
	path, err := os.Executable()
	if err != nil {
		return err
	}
	dir, name := filepath.Dir(path), filepath.Base(path)
	if name == "wiz-preview.exe" {
		// Older ShellWiz versions can start a shell when called without arguments.
		return launch(filepath.Join(dir, "ShellWiz.exe"), "--preview")
	}
	if runtime.GOOS == "darwin" && filepath.Base(dir) == "MacOS" {
		root := filepath.Clean(filepath.Join(dir, "../../.."))
		return launch("/usr/bin/open", "-b", "com.apple.Terminal", filepath.Join(root, name))
	}
	if runtime.GOOS == "linux" && (len(os.Args) != 2 || os.Args[1] != "--console") {
		for _, term := range []string{"/usr/bin/gnome-terminal", "/usr/bin/konsole", "/usr/bin/xterm", "/usr/bin/x-terminal-emulator"} {
			if _, err := os.Stat(term); err == nil {
				sep := "-e"
				if term == "/usr/bin/gnome-terminal" {
					sep = "--"
				}
				return launch(term, sep, path, "--console")
			}
		}
		return errors.New("install a terminal emulator or run the EWZ with ewiz exec")
	}
	program := filepath.Join(dir, "ewz-cli")
	if runtime.GOOS == "windows" {
		program += ".exe"
	}
	if name == "wiz-picker" || name == "wiz-picker.exe" {
		return launch(program)
	}
	return console(program, os.Stdin, os.Stdout, launch)
}

func main() {
	if err := start(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
