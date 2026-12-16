package main

import (
	"errors"
	"strings"
	"testing"
)

func TestCopiesPayloadUsesPQForSingleLabel(t *testing.T) {
	got := copiesPayload("^XA^FO1,1^GFA,2,2,1,:Z64:abc:1234^FS^XZ", 3)
	if got != "^XA^FO1,1^GFA,2,2,1,:Z64:abc:1234^FS^PQ3^XZ\n" {
		t.Fatalf("got %q", got)
	}
}

func TestCopiesPayloadRepeatsWhenNotSafe(t *testing.T) {
	cases := map[string]string{
		"two labels":   "^XA^FDa^FS^XZ\n^XA^FDb^FS^XZ",
		"existing PQ":  "^XA^FDa^FS^PQ2^XZ",
		"lowercase pq": "^XA^FDa^FS^pq2^XZ",
		"no envelope":  "hello",
	}
	for name, in := range cases {
		got := copiesPayload(in, 2)
		want := strings.Repeat(ensureTrailingNewline(in), 2)
		if got != want {
			t.Errorf("%s: got %q want %q", name, got, want)
		}
	}
	if got := copiesPayload("^XA^XZ", 1); got != "^XA^XZ\n" {
		t.Errorf("one copy: %q", got)
	}
}

type fakeSpooler struct {
	failAuto bool
	accept   map[string]bool
	tried    []string
}

func (f *fakeSpooler) StartRawDocument(string) error {
	f.tried = append(f.tried, "auto")
	if f.failAuto {
		return errors.New("The data is invalid.")
	}
	return nil
}

func (f *fakeSpooler) StartDocument(_ string, dt string) error {
	f.tried = append(f.tried, dt)
	if f.accept[dt] {
		return nil
	}
	return errors.New("The data is invalid.")
}

func TestStartRawDocFallsBackToOtherDatatypes(t *testing.T) {
	f := &fakeSpooler{failAuto: true, accept: map[string]bool{"XPS_PASS": true}}
	dt, err := startRawDoc(f, "label")
	if err != nil || dt != "XPS_PASS" {
		t.Fatalf("dt=%q err=%v tried=%v", dt, err, f.tried)
	}
	if strings.Join(f.tried, ",") != "auto,RAW,XPS_PASS" {
		t.Fatalf("tried %v", f.tried)
	}
}

func TestStartRawDocReportsEveryAttempt(t *testing.T) {
	f := &fakeSpooler{failAuto: true, accept: map[string]bool{}}
	_, err := startRawDoc(f, "label")
	if err == nil {
		t.Fatal("expected error")
	}
	for _, part := range []string{"start document", "driver default", "RAW", "XPS_PASS", "The data is invalid."} {
		if !strings.Contains(err.Error(), part) {
			t.Errorf("error %q lacks %q", err, part)
		}
	}
}

func TestStartRawDocAutoSucceeds(t *testing.T) {
	f := &fakeSpooler{}
	dt, err := startRawDoc(f, "label")
	if err != nil || dt != "auto" || len(f.tried) != 1 {
		t.Fatalf("dt=%q err=%v tried=%v", dt, err, f.tried)
	}
}

func TestWithDriversAnnotatesLocalQueuesOnly(t *testing.T) {
	in := []Printer{
		{Name: "LAN", Host: "10.0.0.5", Port: 9100, Kind: KindNetwork},
		{Name: "ZDesigner GK420d", Port: 9100, Kind: KindLocal},
		{Name: "Other", Port: 9100, Kind: KindLocal},
	}
	got := withDrivers(in, map[string]string{"ZDesigner GK420d": "ZDesigner GK420d", "LAN": "x"})
	if got[0].Driver != "" || got[1].Driver != "ZDesigner GK420d" || got[2].Driver != "" {
		t.Fatalf("got %+v", got)
	}
	if in[1].Driver != "" {
		t.Fatal("input mutated")
	}
}

func TestPlatformString(t *testing.T) {
	if p := platform(); !strings.Contains(p, "/") {
		t.Fatalf("platform() = %q", p)
	}
}
