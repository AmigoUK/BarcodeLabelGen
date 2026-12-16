package main

import "runtime"

// platform is the GOOS/GOARCH pair reported for print diagnostics.
func platform() string { return runtime.GOOS + "/" + runtime.GOARCH }
