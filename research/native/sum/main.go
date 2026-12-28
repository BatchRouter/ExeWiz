package main

import (
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"
)

func invalid() {
	fmt.Fprintln(os.Stderr, "invalid")
	os.Exit(2)
}

func main() {
	input := os.Stdin
	if len(os.Args) > 2 {
		invalid()
	}
	if len(os.Args) == 2 {
		file, err := os.Open(os.Args[1])
		if err != nil {
			invalid()
		}
		defer file.Close()
		input = file
	}
	buf, err := io.ReadAll(io.LimitReader(input, 4097))
	if err != nil || len(buf) > 4096 {
		invalid()
	}
	fields := strings.FieldsFunc(string(buf), func(r rune) bool {
		return r == ' ' || r == '\r' || r == '\n' || r == '\t'
	})
	if len(fields) == 0 {
		invalid()
	}
	var total int64
	for _, field := range fields {
		n, err := strconv.ParseInt(field, 10, 32)
		if err != nil || field[0] == '+' {
			invalid()
		}
		total += n
	}
	fmt.Println(total)
}
