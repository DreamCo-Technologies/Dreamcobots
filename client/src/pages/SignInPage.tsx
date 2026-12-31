import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "wouter";
import Seo from "@/components/Seo";
import { Button } from "@/components/ui/button";
import { takeSignInReturnTo } from "@/lib/conversation-auth";

type ProviderStatus = { provider: "google" | "apple"; configured: boolean };
type Session = { authenticated: boolean; profile?: { name?: string; email?: string } };

const LABELS: Record<ProviderStatus["provider"], string> = { google: "Google", apple: "Apple" };

export default function SignInPage() {
  const status = new URLSearchParams(window.location.search).get("status");
  const session = useQuery<Session>({ queryKey: ["/api/auth/session"], staleTime: 0 });
  const providers = useQuery<{ providers: ProviderStatus[] }>({ queryKey: ["/api/auth/providers"] });
  const signedIn = session.data?.authenticated === true;
  const ready = (providers.data?.providers ?? []).filter((provider) => provider.configured);

  useEffect(() => {
    if (status === "success" && signedIn) window.location.replace(takeSignInReturnTo());
  }, [status, signedIn]);

  return (
    <div className="min-h-screen buddy-glow">
      <Seo title="Sign in — Buddy" description="Sign in to use your Buddy chats and tools." />
      <main className="buddy-container py-10 md:py-16">
        <div className="buddy-card rounded-3xl border-border/60 p-8 md:p-12 max-w-xl mx-auto">
          <h1 className="text-3xl">{signedIn ? "You're signed in" : "Sign in to Buddy"}</h1>
          <p className="mt-3 text-muted-foreground" role="status" data-testid="sign-in-status">
            {signedIn
              ? `Signed in as ${session.data?.profile?.email ?? session.data?.profile?.name ?? "your account"}.`
              : status === "failed"
                ? "Sign-in didn't finish. Try again."
                : providers.isLoading
                  ? "Checking sign-in options…"
                  : ready.length > 0
                    ? "Your chats and AI tools need an account. Plans and the bot catalog are open to everyone."
                    : "Sign-in isn't set up on this server yet. Plans and the bot catalog are still open."}
          </p>
          {!signedIn && ready.length > 0 && (
            <div className="mt-6 flex flex-col gap-3">
              {ready.map(({ provider }) => (
                <Button key={provider} asChild className="rounded-xl" data-testid={`sign-in-${provider}`}>
                  <a href={`/api/auth/${provider}/start`}>Continue with {LABELS[provider]}</a>
                </Button>
              ))}
            </div>
          )}
          <div className="mt-6 flex gap-4 text-sm">
            <Link href="/" className="underline">Home</Link>
            <Link href="/pricing" className="underline">Plans</Link>
            <Link href="/bots" className="underline">Bots</Link>
          </div>
        </div>
      </main>
    </div>
  );
}
