"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { ErrorState, LoadingState } from "./states";
import { useAsync } from "./use-async";
import { errorMessage } from "./utils";

export function DailyNoteCard({ today }: { today: string }) {
  const [day, setDay] = useState(today);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Günlük not</CardTitle>
        <CardDescription>
          Notun hesabında sana özeldir. Koçta taslak açıp gönderirsen sohbet içeriği olur; LLM işlemesi açıksa harici sağlayıcıya da gidebilir.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Label htmlFor="daily-note-day">Tarih</Label>
        <Input id="daily-note-day" type="date" value={day} max={today}
          onChange={(event) => setDay(event.target.value)} />
        {day && day <= today && <NoteEditor key={day} day={day} />}
      </CardContent>
    </Card>
  );
}

function NoteEditor({ day }: { day: string }) {
  const note = useAsync(useCallback(() => api.dailyNote(day), [day]));
  const [draft, setDraft] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const text = draft ?? note.data?.text ?? "";

  async function write(remove: boolean) {
    setPending(true);
    setError(null);
    setStatus("");
    try {
      if (remove) {
        await api.deleteDailyNote(day);
        note.setData(null);
        setStatus("Not silindi.");
      } else {
        note.setData(await api.saveDailyNote(day, text));
        setStatus("Not kaydedildi.");
      }
      setDraft(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(false);
    }
  }

  if (note.loading) return <LoadingState label="Not yükleniyor…" />;
  if (note.error) return <ErrorState message={note.error} onRetry={note.reload} />;

  return (
    <form className="space-y-3" onSubmit={(event) => {
      event.preventDefault();
      if (!pending && text.trim()) void write(false);
    }}>
      <Label htmlFor="daily-note-text">Notun</Label>
      <Textarea id="daily-note-text" maxLength={1000} value={text} disabled={pending}
        onChange={(event) => { setDraft(event.target.value); setStatus(""); }} />
      {error && <ErrorState message={error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending || !text.trim() || draft === null}>Kaydet</Button>
        {note.data && (
          <Button type="button" variant="outline" disabled={pending} onClick={() => void write(true)}>Sil</Button>
        )}
        {note.data && draft === null && !pending && (
          <Link className={buttonVariants({ variant: "outline" })} href={`/koc?not=${day}`}>
            Koçta taslak aç
          </Link>
        )}
      </div>
      <p role="status" className="text-sm text-muted-foreground">{status}</p>
    </form>
  );
}
