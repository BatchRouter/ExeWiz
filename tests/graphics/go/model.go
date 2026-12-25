package main

import (
	"errors"
	"math"
	"strconv"
	"strings"
)

type tally struct{ count, limit int }

func newTally(text string) (*tally, error) {
	if strings.HasSuffix(text, "\n") {
		text = strings.TrimSuffix(text[:len(text)-1], "\r")
	}
	n, err := strconv.ParseUint(text, 10, 16)
	if err != nil || n == 0 || n > 999 {
		return nil, errors.New("invalid assets/limit.txt")
	}
	return &tally{limit: int(n)}, nil
}
func (t *tally) add()   { t.count = min(t.count+1, t.limit) }
func (t *tally) undo()  { t.count = max(t.count-1, 0) }
func (t *tally) reset() { t.count = 0 }

type pose struct{ angle, morph, x, y float32 }

func motion(seconds float64) pose {
	wave := func(period float64) float32 {
		return float32(1 - math.Abs(math.Mod(seconds, period)*2/period-1))
	}
	angle := math.Mod(seconds, 6) * math.Pi / 3
	return pose{float32(angle), float32(.5 - .5*math.Cos(angle)), wave(4), wave(3)}
}

func verify() bool {
	t, err := newTally("7\r\n")
	if err != nil {
		return false
	}
	for range 10 {
		t.add()
	}
	if t.count != 7 {
		return false
	}
	t.undo()
	if t.count != 6 {
		return false
	}
	t.reset()
	t.undo()
	_, err = newTally("0")
	return t.count == 0 && err != nil && motion(3).morph == 1 && motion(6).morph == 0 &&
		motion(86400).angle == 0 && motion(2).x == 1 && motion(1.5).y == 1
}
