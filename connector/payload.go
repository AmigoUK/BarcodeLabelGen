package main

import (
	"fmt"
	"strings"
)

// copiesPayload builds the bytes for `copies` labels. A single-label ZPL
// without its own ^PQ gets ^PQ<n> injected before ^XZ and is sent once — the
// printer reprints from memory instead of receiving (and decompressing) a
// possibly large raster label n times. Anything else is repeated.
func copiesPayload(zpl string, copies int) string {
	if copies < 1 {
		copies = 1
	}
	body := ensureTrailingNewline(zpl)
	if copies == 1 {
		return body
	}
	upper := strings.ToUpper(zpl)
	end := strings.LastIndex(zpl, "^XZ")
	if strings.Count(upper, "^XA") == 1 && strings.Count(upper, "^XZ") == 1 &&
		!strings.Contains(upper, "^PQ") && end > strings.Index(zpl, "^XA") {
		return ensureTrailingNewline(fmt.Sprintf("%s^PQ%d%s", zpl[:end], copies, zpl[end:]))
	}
	return strings.Repeat(body, copies)
}

// docSpooler is the part of the Windows printer handle used to open a RAW
// document (an interface so the fallback order is testable off Windows).
type docSpooler interface {
	StartRawDocument(name string) error
	StartDocument(name, datatype string) error
}

// startRawDoc opens a pass-through document. The driver-derived datatype
// (RAW, or XPS_PASS for XPS/v4 drivers) is tried first; some drivers and
// print processors reject it ("The data is invalid."), so RAW and XPS_PASS
// are tried explicitly. Returns the datatype that worked ("auto" for the
// first attempt) or an error naming every attempt.
func startRawDoc(p docSpooler, name string) (string, error) {
	err := p.StartRawDocument(name)
	if err == nil {
		return "auto", nil
	}
	attempts := []string{"driver default: " + err.Error()}
	for _, dt := range []string{"RAW", "XPS_PASS"} {
		e := p.StartDocument(name, dt)
		if e == nil {
			return dt, nil
		}
		attempts = append(attempts, dt+": "+e.Error())
	}
	return "", fmt.Errorf("start document failed (%s)", strings.Join(attempts, "; "))
}
