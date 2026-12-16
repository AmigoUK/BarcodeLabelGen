package main

import (
	"fmt"
	"regexp"
	"strings"
)

// Printer languages (F42). An empty language means ZPL — what servers and
// browsers older than 0.8.0 send.
const (
	LangZPL    = "zpl"
	LangTSPL   = "tspl"
	LangTPCL   = "tpcl"
	LangSystem = "system"
)

// SupportedLanguages is reported by /status so the print dialog can tell an
// old connector from a new one.
var SupportedLanguages = []string{LangZPL, LangTSPL, LangTPCL}

var (
	tsplPrintRE = regexp.MustCompile(`(?m)^[ \t]*PRINT[ \t]+\d`)
	tsplPrint1  = regexp.MustCompile(`(?m)^([ \t]*PRINT[ \t]+)1([ \t]*\r?)$`)
	tpclIssue1  = "{XS;I,0001,"
)

func normLang(lang string) string {
	l := strings.ToLower(strings.TrimSpace(lang))
	if l == "" {
		return LangZPL
	}
	return l
}

// validatePayload is the agent-side sanity gate per language.
func validatePayload(lang string, data []byte) (bool, string) {
	switch l := normLang(lang); l {
	case LangZPL:
		return looksLikeZPL(data)
	case LangTPCL:
		s := strings.TrimSpace(string(data))
		if s == "" {
			return false, "payload is empty"
		}
		if !strings.HasPrefix(s, "{") {
			return false, "payload is not TPCL (must start with '{')"
		}
		if !strings.Contains(s, "{XS") {
			return false, "payload contains no {XS issue command"
		}
		return true, ""
	case LangTSPL:
		s := strings.TrimSpace(string(data))
		if s == "" {
			return false, "payload is empty"
		}
		for _, prefix := range []string{"<", "%PDF", "{", "^XA"} {
			if strings.HasPrefix(strings.ToUpper(s), strings.ToUpper(prefix)) {
				return false, "payload is not TSPL"
			}
		}
		if !tsplPrintRE.MatchString(s) {
			return false, "payload contains no PRINT command"
		}
		return true, ""
	case LangSystem:
		return false, "regular printer: raw label data can't be printed, download the PDF"
	default:
		return false, fmt.Sprintf("unsupported printer language %q", l)
	}
}

// copiesPayloadLang builds the bytes for `copies` labels: the label's own
// quantity is set when it holds exactly one label, otherwise it is repeated.
func copiesPayloadLang(lang, payload string, copies int) string {
	if copies < 1 {
		copies = 1
	}
	switch normLang(lang) {
	case LangTPCL:
		body := ensureTrailingNewline(payload)
		if copies == 1 {
			return body
		}
		if strings.Count(payload, "{XS") == 1 && strings.Count(payload, tpclIssue1) == 1 {
			return strings.Replace(body, tpclIssue1, fmt.Sprintf("{XS;I,%04d,", copies), 1)
		}
		return strings.Repeat(body, copies)
	case LangTSPL:
		body := ensureTrailingNewline(payload)
		if copies == 1 {
			return body
		}
		if len(tsplPrintRE.FindAllStringIndex(payload, -1)) == 1 && tsplPrint1.MatchString(body) {
			return tsplPrint1.ReplaceAllString(body, fmt.Sprintf("${1}%d${2}", copies))
		}
		return strings.Repeat(body, copies)
	default:
		return copiesPayload(payload, copies)
	}
}

// PrintLang prints a payload in `lang`. ZPL keeps its own copy handling (and
// CUPS -n); other languages get their copies folded into one payload.
func PrintLang(p Printer, lang, payload string, copies int) error {
	if normLang(lang) == LangZPL {
		return Print(p, payload, copies)
	}
	if copies > MaxCopies {
		copies = MaxCopies
	}
	return Print(p, copiesPayloadLang(lang, payload, copies), 1)
}
