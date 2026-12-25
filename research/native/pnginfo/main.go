// PNGInfo reports dimensions and counts pixels with less than full opacity.
// Pass one PNG on standard input. The output is a single JSON record.
package main

import (
	"bytes"
	"fmt"
	"image/png"
	"io"
	"os"
)

func inspect() error {
	const limit = 16 << 20
	data, err := io.ReadAll(io.LimitReader(os.Stdin, limit+1))
	if err != nil {
		return err
	}
	if len(data) > limit {
		return fmt.Errorf("PNG exceeds 16 MiB")
	}
	cfg, err := png.DecodeConfig(bytes.NewReader(data))
	if err != nil {
		return err
	}
	if int64(cfg.Width)*int64(cfg.Height) > 16_000_000 {
		return fmt.Errorf("image too large")
	}
	img, err := png.Decode(bytes.NewReader(data))
	if err != nil {
		return err
	}
	count := 0
	for y := 0; y < cfg.Height; y++ {
		for x := 0; x < cfg.Width; x++ {
			_, _, _, a := img.At(x, y).RGBA()
			if a < 65535 {
				count++
			}
		}
	}
	fmt.Printf("{\"width\":%d,\"height\":%d,\"nonOpaque\":%d}\n", cfg.Width, cfg.Height, count)
	return nil
}

func main() {
	if err := inspect(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
