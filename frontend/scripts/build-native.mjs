#!/usr/bin/env node
// Bouwt de studio als statische app-bundel voor Capacitor (iOS/Android).
// Gebruik: NEXT_PUBLIC_API_URL=https://jouw-backend.nl npm run build:native

import { spawn } from "node:child_process";

const apiUrl = (process.env.NEXT_PUBLIC_API_URL || "").trim();

if (!apiUrl) {
  console.error(
    "Zet eerst NEXT_PUBLIC_API_URL naar je online backend, bijvoorbeeld:\n" +
      "  NEXT_PUBLIC_API_URL=https://clipgenius-ai.onrender.com npm run build:native",
  );
  process.exit(1);
}

const child = spawn("next", ["build"], {
  stdio: "inherit",
  shell: process.platform === "win32",
  env: {
    ...process.env,
    NEXT_PUBLIC_STATIC_EXPORT: "1",
    NEXT_PUBLIC_NATIVE_APP: "1",
    NEXT_PUBLIC_API_URL: apiUrl,
  },
});

child.on("exit", (code) => {
  if (code !== 0) {
    console.error(`De native build is gestopt met code ${code}.`);
  }
  process.exit(code ?? 1);
});
