// Package exewizsdk reads ExeWiz SDK v1 metadata and paths.
package exewizsdk

import (
	"fmt"
	"os"
	"path/filepath"
)

func Available() bool { return os.Getenv("EXEWIZ_SDK_VERSION") == "1" }

func Get(name string) (string, error) {
	if !Available() {
		return "", fmt.Errorf("ExeWiz SDK v1 is unavailable")
	}
	value, found := os.LookupEnv(name)
	if !found {
		return "", fmt.Errorf("missing ExeWiz SDK field %s", name)
	}
	return value, nil
}

func SavePath(slot string) (string, error) {
	if len(slot) < 1 || len(slot) > 64 {
		return "", fmt.Errorf("invalid ExeWiz save slot")
	}
	for i, character := range slot {
		if !(character >= 'a' && character <= 'z' || character >= '0' && character <= '9' ||
			i > 0 && (character == '-' || character == '_')) {
			return "", fmt.Errorf("invalid ExeWiz save slot")
		}
	}
	folder, err := Get("EXEWIZ_SAVE_DIR")
	if err != nil {
		return "", err
	}
	return filepath.Join(folder, "slot-"+slot+".txt"), nil
}
