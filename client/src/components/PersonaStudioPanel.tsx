import { useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import { parsePersonaStudioProfile, type PersonaStudioProfile } from "@shared/persona-studio";

const DEFAULT_PROFILE = parsePersonaStudioProfile({});
const SLIDERS = [
  ["witAndCuriosity", "Wit & curiosity"],
  ["directness", "Directness"],
  ["warmth", "Warmth"],
  ["expressiveness", "Expressiveness"],
  ["humor", "Humor"],
  ["formality", "Formality"],
  ["empathy", "Empathy"],
] as const;

type SliderKey = (typeof SLIDERS)[number][0];

export default function PersonaStudioPanel() {
  const [profile, setProfile] = useState<PersonaStudioProfile>(DEFAULT_PROFILE);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [authenticated, setAuthenticated] = useState<boolean | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    let active = true;
    fetch("/api/buddy/persona-studio", { credentials: "same-origin" })
      .then(async (response) => {
        if (response.status === 401) {
          if (active) setAuthenticated(false);
          return null;
        }
        if (!response.ok) throw new Error("Could not load saved persona preferences.");
        return response.json();
      })
      .then((result) => {
        if (!active || !result) return;
        setAuthenticated(true);
        if (result.profile) {
          const parsed = parsePersonaStudioProfile(result.profile);
          setProfile(parsed);
        }
      })
      .catch(() => {
        if (active) toast({ title: "Persona preferences unavailable", description: "The saved profile could not be loaded. Your edits will not be represented as saved until the server confirms them.", variant: "destructive" });
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [toast]);

  function update<K extends keyof PersonaStudioProfile>(key: K, value: PersonaStudioProfile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  function updateSlider(key: SliderKey, value: number) {
    update(key, value);
  }

  async function save() {
    setSaving(true);
    try {
      const response = await fetch("/api/buddy/persona-studio", {
        method: "PUT",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile),
      });
      if (response.status === 401) {
        setAuthenticated(false);
        throw new Error("Sign in to Buddy before saving your persona.");
      }
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.message || "Persona preferences were not saved.");
      setProfile(parsePersonaStudioProfile(result.profile));
      setAuthenticated(true);
      toast({ title: "Persona preferences saved", description: "Buddy will apply these preferences to your authenticated chat sessions." });
    } catch (error) {
      toast({ title: "Save not confirmed", description: error instanceof Error ? error.message : "The server did not confirm this save.", variant: "destructive" });
    } finally {
      setSaving(false);
    }
  }

  const lines = (value: string) => value.split("\n").map((item) => item.trim()).filter(Boolean);

  return (
    <Card className="rounded-2xl p-6 md:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold">Persona Studio</h2>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">Customize how Buddy communicates. Preferences are saved to your signed-in account and applied to standard, streaming, and audio chat prompts.</p>
        </div>
        <span className="rounded-full border px-3 py-1 text-xs">{loading ? "Loading" : authenticated === true ? "Account connected" : authenticated === false ? "Sign-in required" : "Connection unavailable"}</span>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <label className="text-sm font-medium">Persona name
          <Input className="mt-2" maxLength={64} value={profile.personaName} onChange={(event) => update("personaName", event.target.value)} />
        </label>
        <label className="text-sm font-medium">Primary language
          <Input className="mt-2" maxLength={64} value={profile.primaryLanguage} onChange={(event) => update("primaryLanguage", event.target.value)} placeholder="en-US" />
        </label>
        <label className="text-sm font-medium">Additional languages (comma-separated)
          <Input className="mt-2" value={profile.secondaryLanguages.join(", ")} onChange={(event) => update("secondaryLanguages", event.target.value.split(",").map((item) => item.trim()).filter(Boolean).slice(0, 10))} />
        </label>
        <label className="text-sm font-medium">Dialect preference
          <Input className="mt-2" maxLength={96} value={profile.dialect} onChange={(event) => update("dialect", event.target.value)} placeholder="Optional; only what you select" />
        </label>
        <label className="text-sm font-medium">Region / locale
          <Input className="mt-2" maxLength={96} value={profile.regionLocale} onChange={(event) => update("regionLocale", event.target.value)} placeholder="Optional" />
        </label>
        <label className="text-sm font-medium">Communication style
          <select className="mt-2 w-full rounded-md border bg-background px-3 py-2" value={profile.communicationStyle} onChange={(event) => update("communicationStyle", event.target.value as PersonaStudioProfile["communicationStyle"])}>
            <option value="balanced">Balanced</option><option value="concise">Concise</option><option value="teacher">Patient teacher</option><option value="professional">Professional</option><option value="creative">Creative</option>
          </select>
        </label>
        <label className="text-sm font-medium">Built-in voice preset (not voice cloning)
          <select className="mt-2 w-full rounded-md border bg-background px-3 py-2" value={profile.voicePreset} onChange={(event) => update("voicePreset", event.target.value as PersonaStudioProfile["voicePreset"])}>
            <option value="alloy">Alloy</option><option value="echo">Echo</option><option value="fable">Fable</option><option value="onyx">Onyx</option><option value="nova">Nova</option><option value="shimmer">Shimmer</option>
          </select>
        </label>
        <label className="text-sm font-medium md:col-span-2">Cultural presentation (user-defined)
          <Input className="mt-2" maxLength={160} value={profile.culturalPresentation} onChange={(event) => update("culturalPresentation", event.target.value)} />
        </label>
        <label className="text-sm font-medium md:col-span-2">Communication notes
          <Textarea className="mt-2" maxLength={1200} value={profile.culturalCommunicationNotes} onChange={(event) => update("culturalCommunicationNotes", event.target.value)} placeholder="Describe communication preferences you want Buddy to follow." />
        </label>
      </div>

      <div className="mt-7">
        <h3 className="font-semibold">Personality controls</h3>
        <p className="text-sm text-muted-foreground">Each setting is bounded from 0 to 100 percent.</p>
        <div className="mt-4 grid gap-x-8 gap-y-5 md:grid-cols-2">
          {SLIDERS.map(([key, label]) => (
            <label key={key} className="block text-sm">
              <span className="flex justify-between gap-3"><span>{label}</span><span className="tabular-nums text-muted-foreground">{Math.round(profile[key] * 100)}%</span></span>
              <input className="mt-2 w-full" type="range" min="0" max="1" step="0.01" value={profile[key]} onChange={(event) => updateSlider(key, Number(event.target.value))} />
            </label>
          ))}
        </div>
      </div>

      <div className="mt-7 grid gap-4 md:grid-cols-2">
        <label className="text-sm font-medium">Catchphrases (one per line)
          <Textarea className="mt-2" maxLength={1600} value={profile.catchphrases.join("\n")} onChange={(event) => update("catchphrases", lines(event.target.value).slice(0, 12))} />
        </label>
        <label className="text-sm font-medium">Custom communication rules (one per line)
          <Textarea className="mt-2" maxLength={4800} value={profile.customRules.join("\n")} onChange={(event) => update("customRules", lines(event.target.value).slice(0, 20))} />
        </label>
        <label className="text-sm font-medium md:col-span-2">Boundaries and things Buddy should avoid (one per line)
          <Textarea className="mt-2" maxLength={4800} value={profile.boundaries.join("\n")} onChange={(event) => update("boundaries", lines(event.target.value).slice(0, 20))} />
        </label>
      </div>

      <label className="mt-5 flex items-center gap-3 text-sm">
        <input type="checkbox" checked={profile.allowInterruption} onChange={(event) => update("allowInterruption", event.target.checked)} />
        Preferred interruption setting when a supported voice transport is connected
      </label>

      <div className="mt-6 rounded-xl border p-4 text-sm text-muted-foreground">
        Custom voice cloning, face/avatar assets, family/friend consent enrollment, and licensed media binding are not activated by this panel. Those require the separate CAP-11 media authorization and verified media transport path; this panel will not claim those assets are connected.
      </div>
      <div className="mt-6 flex justify-end">
        <Button onClick={save} disabled={loading || saving} className="rounded-xl">{saving ? "Saving…" : "Save persona preferences"}</Button>
      </div>
    </Card>
  );
}
