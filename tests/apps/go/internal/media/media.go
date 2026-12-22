package media

import (
	"encoding/binary"
	"os"
)

func Transform() bool {
	b, err := os.ReadFile("input.bin")
	if err != nil || len(b) != 2000 {
		return false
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
		return false
	}
	return true
}
