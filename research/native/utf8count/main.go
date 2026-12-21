package main

import (
	"fmt"
	"io"
	"os"
	"unicode/utf8"
)

func main() {
	b, err := io.ReadAll(io.LimitReader(os.Stdin, 4097))
	if err != nil || len(b) > 4096 || !utf8.Valid(b) {
		fmt.Fprintln(os.Stderr, "invalid input")
		os.Exit(2)
	}
	fmt.Printf("%d bytes, %d code points\n", len(b), utf8.RuneCount(b))
}
