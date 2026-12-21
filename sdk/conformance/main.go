package main

import (
	"encoding/binary"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"tally/exewizsdk"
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
	case "media":
		b, err := os.ReadFile("input.bin")
		if err != nil || len(b) != 2000 {
			os.Exit(2)
		}
		for i := 16; i < 1040; i += 4 {
			for j := i; j < i+3; j++ {
				b[j] = byte((int(b[j])*int(b[i+3]) + 127) / 255)
			}
		}
		for i := 1040; i < len(b); i += 2 {
			v := int16(binary.LittleEndian.Uint16(b[i:]))
			binary.LittleEndian.PutUint16(b[i:], uint16(int16(float64(v)*0.5)))
		}
		if os.WriteFile("output.bin", b, 0600) != nil {
			os.Exit(2)
		}
		return
	case "add":
		count = min(count+1, 999)
	case "undo":
		count = max(count-1, 0)
	case "reset":
		count = 0
	default:
		os.Exit(2)
	}
	fmt.Println(count)
}
