/**
 * Settings → Devices: local connector agents (blg-connector). Creating a
 * device mints its Bearer token, shown exactly once — afterwards only the
 * hash lives server-side.
 */

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { CopyDiagnostics } from "../components/CopyDiagnostics";
import { fetchDeviceReport } from "../lib/printDiagnostics";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";
import { fetchCaptureZpl, useCaptures, useDeleteCapture } from "../hooks/useCaptures";
import { useCreateDevice, useDeleteDevice, useDevices } from "../hooks/useDevices";
import { useCreateTemplate, useLabelFormats } from "../hooks/useTemplates";
import { useParseZpl } from "../hooks/useZpl";
import { ApiError } from "../lib/api";
import type { Capture, Device, DevicePrinter } from "../lib/types";
import { CURRENT_CONNECTOR_VERSION, connectorState } from "../lib/connectorVersion";
import { usePrinterSettings, useSavePrinterLanguage } from "../hooks/usePrinterSettings";
import { PRINTER_LANGUAGES, resolveLanguage, type PrinterLanguage } from "../lib/printerLanguage";
import { ConnectPrinterWizard } from "./ConnectPrinterWizard";

function formatDate(iso: string | null, neverLabel: string): string {
  if (!iso) return neverLabel;
  return new Date(iso).toLocaleString();
}

export function DevicesPage() {
  const { t } = useTranslation();
  const { data: devices, isLoading } = useDevices();
  const deleteDevice = useDeleteDevice();
  const [showCreate, setShowCreate] = useState(false);
  const [showWizard, setShowWizard] = useState(false);

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">{t("devices.title")}</h1>
        <div className="flex items-center gap-3">
          <button
            className="text-sm text-slate-400 hover:text-slate-200"
            onClick={() => setShowCreate(true)}
          >
            {t("devices.createAdvanced")}
          </button>
          <Button onClick={() => setShowWizard(true)}>🖨 {t("wizard.connectButton")}</Button>
        </div>
      </header>

      <p className="max-w-3xl text-sm text-slate-400">{t("devices.intro")}</p>

      {isLoading && <p className="text-slate-400">{t("common.loading")}</p>}

      {devices && devices.length === 0 && (
        <p className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-sm text-slate-400">
          {t("devices.empty")}
        </p>
      )}

      {devices && devices.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-slate-800">
          <table className="w-full text-sm">
            <thead className="bg-slate-900 text-left text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">{t("devices.name")}</th>
                <th className="px-4 py-3">{t("devices.status")}</th>
                <th className="px-4 py-3">{t("devices.printers")}</th>
                <th className="px-4 py-3">{t("devices.lastSeen")}</th>
                <th className="px-4 py-3">{t("devices.agentVersion")}</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 bg-slate-900/30">
              {devices.map((d) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-medium">{d.name}</td>
                  <td className="px-4 py-3">
                    <DeviceStatus device={d} />
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-300">
                    {d.printers.length === 0 ? (
                      "—"
                    ) : (
                      <ul className="space-y-1">
                        {d.printers.map((p) => (
                          <li key={p.name} className="flex flex-wrap items-center gap-2">
                            <span>
                              {p.kind === "local"
                                ? `${p.name} (${t("devices.localPrinter")})`
                                : p.name}
                            </span>
                            <PrinterLanguageSelect printer={p} />
                          </li>
                        ))}
                      </ul>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {formatDate(d.last_seen_at, t("devices.neverSeen"))}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-400">
                    {d.agent_version ?? "—"}
                    {connectorState(d, CURRENT_CONNECTOR_VERSION).outdated && (
                      <span
                        className="ml-2 rounded bg-amber-950 px-1.5 py-0.5 font-sans text-[11px] text-amber-300"
                        title={t("devices.outdatedHint", { current: CURRENT_CONNECTOR_VERSION })}
                      >
                        {t("devices.outdated")}
                      </span>
                    )}
                  </td>
                  <td className="space-y-1 px-4 py-3 text-right">
                    <CopyDiagnostics getReport={() => fetchDeviceReport(d.id)} />
                    <Button
                      variant="ghost"
                      onClick={() => {
                        if (window.confirm(t("devices.confirmDelete", { name: d.name }))) {
                          deleteDevice.mutate(d.id);
                        }
                      }}
                    >
                      {t("common.delete")}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <CreateDeviceModal open={showCreate} onClose={() => setShowCreate(false)} />
      <ConnectPrinterWizard open={showWizard} onClose={() => setShowWizard(false)} />

      <CapturesInbox devices={devices ?? []} />
    </div>
  );
}

function DeviceStatus({ device }: { device: Device }) {
  const { t } = useTranslation();
  const { seen } = connectorState(device, CURRENT_CONNECTOR_VERSION);
  if (seen === "online") {
    return (
      <span className="inline-flex items-center gap-1.5 text-emerald-400">
        <span className="h-2 w-2 rounded-full bg-emerald-400" />
        {t("devices.online")}
      </span>
    );
  }
  if (seen === "offline") {
    return (
      <span className="inline-flex items-center gap-1.5 text-slate-500">
        <span className="h-2 w-2 rounded-full bg-slate-600" />
        {t("devices.offline")}
      </span>
    );
  }
  return (
    <details className="max-w-sm">
      <summary className="inline-flex cursor-pointer items-center gap-1.5 text-amber-300">
        <span className="h-2 w-2 rounded-full bg-amber-400" />
        {t("devices.neverConnected")}
        <span className="text-xs text-slate-500 underline">{t("devices.whatToCheck")}</span>
      </summary>
      <ol className="mt-2 list-decimal space-y-1 pl-5 text-xs text-slate-400">
        <li>{t("devices.check1")}</li>
        <li>{t("devices.check2", { server: window.location.origin })}</li>
        <li>{t("devices.check3")}</li>
      </ol>
    </details>
  );
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} kB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

function CapturesInbox({ devices }: { devices: Device[] }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { data: captures } = useCaptures();
  const deleteCapture = useDeleteCapture();
  const parseZpl = useParseZpl();
  const createTemplate = useCreateTemplate();
  const { data: formats } = useLabelFormats();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const deviceName = (id: number) => devices.find((d) => d.id === id)?.name ?? `#${id}`;

  const openInEditor = async (capture: Capture) => {
    const customFormat = formats?.find((f) => f.kind === "custom");
    if (!customFormat) return;
    setBusyId(capture.id);
    setError(null);
    try {
      const zpl = await fetchCaptureZpl(capture.id);
      const parsed = await parseZpl.mutateAsync({ zpl, dpi: "auto" });
      const stage = parsed.canvas_data.stage;
      const created = await createTemplate.mutateAsync({
        name: t("captures.templateName", {
          device: deviceName(capture.device_id),
          date: new Date(capture.created_at).toLocaleString(),
        }),
        format_id: customFormat.id,
        width_mm: stage.width_mm,
        height_mm: stage.height_mm,
        canvas_data: parsed.canvas_data,
      });
      navigate(`/templates/${created.id}/edit`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("auth.errors.generic"));
    } finally {
      setBusyId(null);
    }
  };

  const copyZpl = async (capture: Capture) => {
    const zpl = await fetchCaptureZpl(capture.id);
    await navigator.clipboard.writeText(zpl);
    setCopiedId(capture.id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <section className="space-y-3 pt-4">
      <h2 className="text-lg font-semibold">{t("captures.title")}</h2>
      <p className="max-w-3xl text-sm text-slate-400">{t("captures.intro")}</p>

      {captures && captures.length === 0 && (
        <p className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-sm text-slate-400">
          {t("captures.empty")}
        </p>
      )}

      {error && (
        <div className="rounded-md border border-rose-900 bg-rose-950/50 px-3 py-2 text-sm text-rose-300">
          {error}
        </div>
      )}

      {captures && captures.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-slate-800">
          <table className="w-full text-sm">
            <thead className="bg-slate-900 text-left text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">{t("captures.capturedAt")}</th>
                <th className="px-4 py-3">{t("devices.name")}</th>
                <th className="px-4 py-3">{t("captures.size")}</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 bg-slate-900/30">
              {captures.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 text-xs text-slate-300">
                    {new Date(c.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">{deviceName(c.device_id)}</td>
                  <td className="px-4 py-3 text-xs text-slate-400">{formatBytes(c.size_bytes)}</td>
                  <td className="space-x-2 px-4 py-3 text-right">
                    <Button
                      variant="secondary"
                      disabled={busyId !== null}
                      onClick={() => void openInEditor(c)}
                    >
                      {busyId === c.id ? t("common.loading") : t("captures.openInEditor")}
                    </Button>
                    <Button variant="ghost" onClick={() => void copyZpl(c)}>
                      {copiedId === c.id ? t("zpl.copied") : t("zpl.copy")}
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => {
                        if (window.confirm(t("captures.confirmDelete"))) {
                          deleteCapture.mutate(c.id);
                        }
                      }}
                    >
                      {t("common.delete")}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function CreateDeviceModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const create = useCreateDevice();
  const [name, setName] = useState("");
  const [createdToken, setCreatedToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const errorMessage = (() => {
    if (!create.error) return null;
    if (create.error instanceof ApiError && create.error.code === "device_name_taken") {
      return t("devices.errors.nameTaken");
    }
    return t("auth.errors.generic");
  })();

  const reset = () => {
    setName("");
    setCreatedToken(null);
    setCopied(false);
    create.reset();
  };

  if (createdToken) {
    return (
      <Modal
        open={open}
        onClose={() => {
          reset();
          onClose();
        }}
        title={t("devices.tokenCreatedTitle")}
        footer={
          <Button
            onClick={() => {
              reset();
              onClose();
            }}
          >
            {t("common.close")}
          </Button>
        }
      >
        <p className="mb-3 text-sm text-slate-300">{t("devices.tokenCreatedBody")}</p>
        <code className="block break-all rounded-md bg-slate-950 p-3 font-mono text-sm text-emerald-300">
          {createdToken}
        </code>
        <Button
          variant="secondary"
          className="mt-3"
          onClick={() => {
            void navigator.clipboard.writeText(createdToken).then(() => setCopied(true));
          }}
        >
          {copied ? t("devices.copied") : t("devices.copyToken")}
        </Button>
      </Modal>
    );
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t("devices.createTitle")}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            onClick={() =>
              create.mutate(name.trim(), {
                onSuccess: (data) => setCreatedToken(data.token),
              })
            }
            disabled={create.isPending || !name.trim()}
          >
            {t("common.create")}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Input
          label={t("devices.name")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={t("devices.namePlaceholder")}
          required
        />
        <p className="text-xs text-slate-500">{t("devices.createHint")}</p>
        {errorMessage && (
          <div className="rounded-md border border-rose-900 bg-rose-950/50 px-3 py-2 text-sm text-rose-300">
            {errorMessage}
          </div>
        )}
      </div>
    </Modal>
  );
}

/** F42: language of one printer (saved per user, suggested from its name). */
function PrinterLanguageSelect({ printer }: { printer: DevicePrinter }) {
  const { t } = useTranslation();
  const settings = usePrinterSettings();
  const save = useSavePrinterLanguage();
  const value = resolveLanguage(settings.data, printer);
  return (
    <select
      aria-label={t("print.languageFor", { printer: printer.name })}
      className="rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[11px] text-slate-200"
      value={value}
      disabled={save.isPending}
      onChange={(e) =>
        save.mutate({ printer_name: printer.name, language: e.target.value as PrinterLanguage })
      }
    >
      {PRINTER_LANGUAGES.map((l) => (
        <option key={l} value={l}>
          {t(`print.lang.${l}`)}
        </option>
      ))}
    </select>
  );
}
