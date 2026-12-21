// The same source is compiled on each host. No third-party packages or cgo.
package main

import (
	"fmt"
	"io"
	"os"
	"runtime"
)

func main() {
	data, err := io.ReadAll(os.Stdin)
	if err != nil || len(os.Args) != 2 {
		os.Exit(2)
	}
	fmt.Printf("%s/%s %s %s\n", runtime.GOOS, runtime.GOARCH, os.Args[1], data)
}
