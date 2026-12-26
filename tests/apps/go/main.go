package main

import (
	"fmt"
	"io"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"tally/exewizsdk"
	"tally/internal/counter"
	"tally/internal/media"
)

func main() {
	slot, err := exewizsdk.SavePath("tally")
	_, invalid := exewizsdk.SavePath("../escape")
	if len(os.Args) != 3 || err != nil || invalid == nil || filepath.Base(slot) != "slot-tally.txt" {
		os.Exit(2)
	}
	count, err := strconv.Atoi(os.Args[1])
	if err != nil {
		os.Exit(2)
	}
	switch os.Args[2] {
	case "http":
		conn, err := net.Dial("tcp4", "127.0.0.1:"+strconv.Itoa(count))
		if err != nil {
			os.Exit(2)
		}
		defer conn.Close()
		if _, err := io.WriteString(conn, "GET /probe HTTP/1.0\r\n\r\n"); err != nil {
			os.Exit(2)
		}
		data, err := io.ReadAll(io.LimitReader(conn, 128))
		const header = "HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n"
		if err != nil || len(data) != len(header)+8 || string(data[:len(header)]) != header {
			os.Exit(2)
		}
		os.Stdout.Write(data[len(header):])
		return
	case "media":
		if !media.Transform() {
			os.Exit(2)
		}
		return
	}
	next, ok := counter.Next(count, os.Args[2])
	if !ok {
		os.Exit(2)
	}
	fmt.Println(next)
}
