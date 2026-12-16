/** App version from package.json, injected at build time by Vite `define`. */
export const APP_VERSION: string = __APP_VERSION__;

const REPO_URL = "https://github.com/AmigoUK/BarcodeLabelGen";

export function releaseUrl(version: string): string {
  return `${REPO_URL}/releases/tag/v${version}`;
}
