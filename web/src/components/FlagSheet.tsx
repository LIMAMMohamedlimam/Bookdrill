import { useState } from "react";
import { api, json } from "../api/client";
import { Button, ErrorNote, Sheet } from "./ui";

// Flag a wrong item. It is hidden right away; optionally a replacement is generated.
export function FlagSheet({
  itemId,
  onClose,
  onFlagged,
}: {
  itemId: number;
  onClose: () => void;
  onFlagged: () => void;
}) {
  const [reason, setReason] = useState("");
  const [regenerate, setRegenerate] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await api(`/items/${itemId}/flag`, {
        method: "POST",
        ...json({ reason: reason.trim() || null, regenerate }),
      });
      onFlagged();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Sheet title="Flag this item" onClose={onClose}>
      <div className="space-y-3">
        <p className="text-sm text-muted">
          It will be hidden from now on. What's wrong with it? (optional)
        </p>
        <textarea
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          rows={3}
          aria-label="What's wrong"
          placeholder="e.g. two options are correct"
          className="w-full rounded-xl border border-line bg-card p-3"
        />
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={regenerate}
            onChange={(e) => setRegenerate(e.target.checked)}
            className="size-5 accent-brand"
          />
          Generate a replacement
        </label>
        <ErrorNote message={error} />
        <Button variant="danger" disabled={busy} onClick={() => void submit()}>
          Flag it
        </Button>
      </div>
    </Sheet>
  );
}
