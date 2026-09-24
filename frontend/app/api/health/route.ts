import { NextRequest } from "next/server";
import { proxyToApi } from "@/lib/proxy-api";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  return proxyToApi(request, "/health");
}
