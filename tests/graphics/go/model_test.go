package main

import (
	"bytes"
	"image/png"
	"testing"
)

func TestState(t *testing.T) {
	if !verify() || motion(2.5).x != .75 || motion(2.25).y != .5 {
		t.Fatal("tally or motion check failed")
	}
	for _, bad := range []string{"7\n\n", "1000", "7x", "-1", "+1", "", "0", "7\x00"} {
		if _, err := newTally(bad); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestPlanet(t *testing.T) {
	image, err := png.Decode(bytes.NewReader(planet))
	if err != nil || image.Bounds().Dx() != 64 || image.Bounds().Dy() != 64 {
		t.Fatal("invalid planet PNG")
	}
}
