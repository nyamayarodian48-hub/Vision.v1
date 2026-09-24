import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

function apiBase(): string {
  return (process.env.API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
}

export async function proxyToApi(request: NextRequest, targetPath: string): Promise<Response> {
  const url = `${apiBase()}${targetPath}${request.nextUrl.search}`;
  const headers = new Headers();
  const pass = ["content-type", "authorization", "x-push-token", "accept", "x-forwarded-for", "x-real-ip"];
  for (const name of pass) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  const init: RequestInit = { method: request.method, headers, cache: "no-store" };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = Buffer.from(await request.arrayBuffer());
  }

  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (err) {
    const message = err instanceof Error ? err.message : "API unreachable";
    return Response.json({ detail: message }, { status: 502 });
  }
  const out = new Headers();
  const contentType = res.headers.get("content-type");
  if (contentType) out.set("content-type", contentType);
  return new Response(res.body, { status: res.status, headers: out });
}
