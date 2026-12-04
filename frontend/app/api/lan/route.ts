import { networkInterfaces } from "node:os";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const PRIVATE = /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/;

export async function GET() {
  const nets = networkInterfaces();
  const names = Object.keys(nets).sort((a, b) => Number(!a.startsWith("en")) - Number(!b.startsWith("en")));
  for (const name of names) {
    for (const net of nets[name] ?? []) {
      if (net.family === "IPv4" && !net.internal && PRIVATE.test(net.address)) {
        return NextResponse.json({ url: `http://${net.address}:${process.env.PORT ?? "3000"}` });
      }
    }
  }
  return NextResponse.json({ url: null });
}
