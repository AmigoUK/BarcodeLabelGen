package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const tpclLabel = "{D0430,0600,0400|}\r\n{C|}\r\n{XS;I,0001,0002C3000|}\r\n"
const tsplLabel = "SIZE 60 mm, 40 mm\nCLS\nTEXT 10,10,\"3\",0,1,1,\"Hi\"\nPRINT 1"

func TestValidatePayloadPerLanguage(t *testing.T) {
	cases := []struct {
		lang, payload string
		ok            bool
	}{
		{"", "^XA^XZ", true},
		{"zpl", "^XA^XZ", true},
		{"zpl", tpclLabel, false},
		{"tpcl", tpclLabel, true},
		{"tpcl", "^XA^XZ", false},
		{"tpcl", "{D0430,0600,0400|}{C|}", false},
		{"tspl", tsplLabel, true},
		{"tspl", "<html></html>", false},
		{"tspl", "CLS\nTEXT 1,1,\"3\",0,1,1,\"x\"", false},
		{"system", "^XA^XZ", false},
		{"pcl", "^XA^XZ", false},
	}
	for _, c := range cases {
		ok, reason := validatePayload(c.lang, []byte(c.payload))
		if ok != c.ok {
			t.Errorf("validatePayload(%q, %q) = %v (%s), want %v", c.lang, c.payload, ok, reason, c.ok)
		}
		if !ok && reason == "" {
			t.Errorf("validatePayload(%q, %q): missing reason", c.lang, c.payload)
		}
	}
}

func TestCopiesPerLanguage(t *testing.T) {
	if got := copiesPayloadLang("tpcl", tpclLabel, 3); !strings.Contains(got, "{XS;I,0003,0002C3000|}") ||
		strings.Count(got, "{XS") != 1 {
		t.Errorf("tpcl copies: %q", got)
	}
	if got := copiesPayloadLang("tspl", tsplLabel, 4); !strings.HasSuffix(strings.TrimSpace(got), "PRINT 4") ||
		strings.Count(got, "PRINT") != 1 {
		t.Errorf("tspl copies: %q", got)
	}
	if got := copiesPayloadLang("zpl", "^XA^XZ", 2); got != "^XA^PQ2^XZ\n" {
		t.Errorf("zpl copies: %q", got)
	}
	two := tpclLabel + tpclLabel
	if got := copiesPayloadLang("tpcl", two, 2); strings.Count(got, "{XS") != 4 {
		t.Errorf("multi-label tpcl should repeat: %q", got)
	}
}

func TestPrintLangSpoolsOnePayload(t *testing.T) {
	dir := t.TempDir()
	p := Printer{Name: "spool", Host: "file://" + dir}
	if err := PrintLang(p, "tpcl", tpclLabel, 2); err != nil {
		t.Fatal(err)
	}
	entries, _ := os.ReadDir(dir)
	if len(entries) != 1 {
		t.Fatalf("expected one spool file, got %v", entries)
	}
	raw, _ := os.ReadFile(filepath.Join(dir, entries[0].Name()))
	if !strings.Contains(string(raw), "{XS;I,0002") || strings.Count(string(raw), "{XS") != 1 {
		t.Errorf("spooled: %q", raw)
	}
}

func TestLocalAPIPrintsTPCLAndReportsLanguages(t *testing.T) {
	dir := t.TempDir()
	cfg := &Config{
		ServerURL: "https://app.example.com:18003",
		Listen:    "127.0.0.1:0",
		Printers:  []Printer{{Name: "spool", Host: "file://" + dir}},
	}
	srv := httptest.NewServer(NewLocalAPI(cfg, &LocalPrinters{}).Handler())
	defer srv.Close()

	resp, err := http.Get(srv.URL + "/status")
	if err != nil {
		t.Fatal(err)
	}
	var status map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&status)
	langs, _ := status["languages"].([]any)
	if len(langs) != 3 {
		t.Errorf("languages: %v", status["languages"])
	}

	body, _ := json.Marshal(map[string]any{"printer": "spool", "zpl": tpclLabel, "copies": 1, "language": "tpcl"})
	post, err := http.Post(srv.URL+"/print", "application/json", strings.NewReader(string(body)))
	if err != nil {
		t.Fatal(err)
	}
	if post.StatusCode != http.StatusOK {
		t.Fatalf("tpcl print: HTTP %d", post.StatusCode)
	}

	bad, _ := json.Marshal(map[string]any{"printer": "spool", "zpl": "^XA^XZ", "language": "system"})
	rej, _ := http.Post(srv.URL+"/print", "application/json", strings.NewReader(string(bad)))
	if rej.StatusCode != http.StatusUnprocessableEntity {
		t.Errorf("system language: HTTP %d, want 422", rej.StatusCode)
	}
}
