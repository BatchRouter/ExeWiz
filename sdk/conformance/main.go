package main

import (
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
