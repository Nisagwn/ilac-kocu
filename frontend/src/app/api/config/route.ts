import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

/** Giriş ekranının bilmesi gereken genel yapılandırma (gizli değer içermez). */
export function GET() {
  return NextResponse.json(
    { demo_mode: process.env.DEMO_MODE === "true" },
    { headers: { "Cache-Control": "no-store" } },
  );
}
