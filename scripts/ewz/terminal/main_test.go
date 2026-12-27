package main

import (
	"io"
	"reflect"
	"strings"
	"testing"
)

func TestExplicitArguments(t *testing.T) {
	var calls [][]string
	run := func(path string, args ...string) error {
		calls = append(calls, append([]string{path}, args...))
		return nil
	}
	input := "unapproved\n\nn\n-F\n雪 $(literal)\n\ny\n\n"
	if err := console("fixed", strings.NewReader(input), io.Discard, run); err != nil {
		t.Fatal(err)
	}
	want := [][]string{{"fixed", "--help"}, {"fixed", "-F", "雪 $(literal)"}}
	if !reflect.DeepEqual(calls, want) {
		t.Fatalf("calls: %q", calls)
	}
}
