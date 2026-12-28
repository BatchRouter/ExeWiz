package main

import (
	_ "embed"
	"fmt"
	"os"
	"runtime"
)

//go:embed assets/limit.txt
var settings string

func main() {
	runtime.LockOSThread()
	state, err := newTally(settings)
	if err == nil {
		err = run(state, len(os.Args) == 2 && os.Args[1] == "--check")
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
