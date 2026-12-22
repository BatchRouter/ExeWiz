package counter

import (
	"os"
	"strconv"
	"strings"
)

func Next(n int, action string) (int, bool) {
	raw, err := os.ReadFile("assets/counter/limit.txt")
	if err != nil {
		return 0, false
	}
	limit, err := strconv.Atoi(strings.TrimSpace(string(raw)))
	if err != nil {
		return 0, false
	}
	switch action {
	case "add":
		return min(n+1, limit), true
	case "undo":
		return max(n-1, 0), true
	case "reset":
		return 0, true
	}
	return 0, false
}
