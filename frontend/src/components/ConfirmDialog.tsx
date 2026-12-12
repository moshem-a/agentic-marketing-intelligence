"use client";

import { useEffect, useId, useRef } from "react";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  confirmTone?: "primary" | "danger";
  onConfirm: () => void;
  onCancel: () => void;
}

/**
 * Accessible Native Modal Dialog following Modern Web Guidance:
 * - Uses native `<dialog>` opened via `showModal()` (browser handles inert, focus trap, Esc, top-layer).
 * - Zero redundant `role="dialog"` or `aria-modal`.
 * - Puts `autoFocus` on the safe Cancel button for destructive/state-changing confirmations.
 * - Resets `dialog.returnValue = ""` on close to avoid stale returnValue leakage.
 */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  confirmTone = "primary",
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close("");
    }
  }, [open]);

  function handleClose() {
    const dlg = dialogRef.current;
    if (!dlg) return;
    const val = dlg.returnValue;
    dlg.returnValue = "";
    if (val === "confirm") {
      onConfirm();
    } else {
      onCancel();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="mi-dialog"
      aria-labelledby={titleId}
      onClose={handleClose}
    >
      <h1 id={titleId} className="text-lg font-semibold mb-2">
        {title}
      </h1>
      <p className="text-sm mb-5" style={{ color: "var(--text-muted)" }}>
        {description}
      </p>
      <form method="dialog" className="flex justify-end gap-2">
        <button
          type="submit"
          value="cancel"
          autoFocus
          className="px-4 py-2 text-sm font-medium rounded-lg border cursor-pointer"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        >
          Cancel
        </button>
        <button
          type="submit"
          value="confirm"
          className={`px-4 py-2 text-sm font-medium rounded-lg text-white cursor-pointer ${
            confirmTone === "danger"
              ? "bg-red-600 hover:bg-red-700"
              : "bg-blue-600 hover:bg-blue-700"
          }`}
        >
          {confirmLabel}
        </button>
      </form>
    </dialog>
  );
}
