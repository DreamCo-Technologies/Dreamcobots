import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { Router } from "wouter";

import AppShell from "../client/src/components/AppShell";
import SignInPage from "../client/src/pages/SignInPage";

(globalThis as any).React = React;

function render(node: React.ReactNode, data: Record<string, unknown>, search = "") {
  (globalThis as any).window = { location: { search, origin: "https://buddy.example", pathname: "/sign-in.html" } };
  (globalThis as any).localStorage = { getItem: () => null };
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, queryFn: () => new Promise(() => {}) } } });
  for (const [key, value] of Object.entries(data)) client.setQueryData([key], value);
  try {
    return renderToStaticMarkup(
      React.createElement(
        QueryClientProvider,
        { client },
        React.createElement(Router, { ssrPath: "/sign-in.html" }, node),
      ),
    );
  } finally {
    client.clear();
    delete (globalThis as any).window;
    delete (globalThis as any).localStorage;
  }
}
const providers = (google: boolean) => ({ providers: [{ provider: "google", configured: google }, { provider: "apple", configured: false }] });

test("the sign-in page offers only the providers that work", () => {
  const html = render(React.createElement(SignInPage), { "/api/auth/session": { authenticated: false }, "/api/auth/providers": providers(true) });
  assert.match(html, /href="\/api\/auth\/google\/start"/);
  assert.doesNotMatch(html, /\/api\/auth\/apple\/start/);
});

test("the sign-in page explains a missing setup, a failed attempt, and a finished sign-in", () => {
  const out = { "/api/auth/session": { authenticated: false } };
  assert.match(render(React.createElement(SignInPage), { ...out, "/api/auth/providers": providers(false) }), /set up on this server yet/);
  assert.match(render(React.createElement(SignInPage), { ...out, "/api/auth/providers": providers(true) }, "?status=failed"), /finish\. Try again/);
  const done = render(React.createElement(SignInPage), {
    "/api/auth/session": { authenticated: true, profile: { email: "member@example.com" } },
    "/api/auth/providers": providers(true),
  });
  assert.match(done, /Signed in as member@example\.com/);
  assert.doesNotMatch(done, /auth\/google\/start/);
});

test("the menu shows visitors a sign-in link and members their chats", () => {
  const visitor = render(React.createElement(AppShell, null, "page"), { "/api/conversations": null });
  assert.match(visitor, /data-testid="menu-sign-in"/);
  const member = render(React.createElement(AppShell, null, "page"), { "/api/conversations": [] });
  assert.doesNotMatch(member, /menu-sign-in/);
  assert.match(member, /No conversations yet/);
});

test("the app serves the sign-in page at the address the server redirects to", () => {
  assert.match(readFileSync("client/src/App.tsx", "utf8"), /<Route path="\/sign-in\.html" component=\{wrap\(SignInPage/);
  assert.match(readFileSync("server/oauth-login.ts", "utf8"), /"\/sign-in\.html"/);
});
