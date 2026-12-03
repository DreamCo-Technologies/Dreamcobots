import { useState } from "react";
import { Link, useLocation } from "wouter";
import AppShell from "@/components/AppShell";
import Seo from "@/components/Seo";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/hooks/use-toast";
import { useQuery, useMutation } from "@tanstack/react-query";
import { apiRequest, queryClient } from "@/lib/queryClient";
import { cn } from "@/lib/utils";
import {
  Bot, BrainCircuit, Activity, RefreshCw, Play, RotateCcw, GitFork as Github,
  GitPullRequest, FolderOpen, FileCode, ExternalLink, CheckCircle2,
  AlertCircle, Clock, DollarSign, Search, ChevronRight, Loader2, XCircle, Shield, Code, Store, ListTodo,
  CheckCheck, Plus, ArrowRight, Bug, GitBranch, Star, Eye, ImageIcon,
} from "lucide-react";
import ImageGeneratorPanel from "@/components/ImageGeneratorPanel";

// ── Money-making API categories ──────────────────────────────────────────────
type RevenueIntegration = {
  id: string;
  category: string;
  name: string;
  docs: string;
  botHint: string;
  purpose: string;
};

const REVENUE_INTEGRATIONS: RevenueIntegration[] = [
  { id: "fiverr", category: "Freelance", name: "Fiverr", docs: "https://developers.fiverr.com", botHint: "DreamSalesPro", purpose: "Research marketplace opportunities and prepare service listings where platform rules permit." },
  { id: "upwork", category: "Freelance", name: "Upwork", docs: "https://developers.upwork.com", botHint: "DreamSalesPro", purpose: "Research contracts and prepare proposals for user review; account access and platform permissions are required." },
  { id: "freelancer", category: "Freelance", name: "Freelancer.com", docs: "https://developers.freelancer.com", botHint: "DreamSalesPro", purpose: "Research freelance projects and prepare response workflows." },
  { id: "amazon", category: "Commerce", name: "Amazon Selling Partner", docs: "https://developer-docs.amazon.com/sp-api/", botHint: "DreamRetail", purpose: "Merchant-authorized catalog, order, inventory, and fulfillment integration planning." },
  { id: "ebay", category: "Commerce", name: "eBay", docs: "https://developer.ebay.com", botHint: "DreamRetail", purpose: "Merchant-authorized listing, order, inventory, and pricing workflows." },
  { id: "etsy", category: "Commerce", name: "Etsy", docs: "https://developers.etsy.com", botHint: "DreamContent", purpose: "Seller-authorized shop, listing, and order workflows." },
  { id: "shopify", category: "Commerce", name: "Shopify", docs: "https://shopify.dev/docs/api", botHint: "DreamBizLaunch", purpose: "Store administration, catalog, order, and customer workflows with merchant authorization." },
  { id: "walmart", category: "Commerce", name: "Walmart Marketplace", docs: "https://developer.walmart.com", botHint: "DreamRetail", purpose: "Marketplace catalog and order integration planning for approved sellers." },
  { id: "sam", category: "Government", name: "SAM.gov", docs: "https://open.gsa.gov/api/sam/", botHint: "DreamAdmin", purpose: "Research public contracting opportunities; no bid or certification claims are submitted automatically." },
  { id: "grants", category: "Government", name: "Grants.gov", docs: "https://www.grants.gov/applicants/applicant-system-to-system", botHint: "DreamAdmin", purpose: "Research grant opportunities and prepare application materials for review." },
  { id: "usaspending", category: "Government", name: "USAspending.gov", docs: "https://api.usaspending.gov/docs/", botHint: "DreamData", purpose: "Analyze public spending data for market intelligence." },
  { id: "census", category: "Government", name: "U.S. Census API", docs: "https://www.census.gov/data/developers.html", botHint: "DreamData", purpose: "Use public demographic and economic data for market research." },
  { id: "bls", category: "Government", name: "BLS Public Data API", docs: "https://www.bls.gov/developers/", botHint: "DreamData", purpose: "Use public labor data for workforce and market research." },
  { id: "coingecko", category: "Market Data", name: "CoinGecko", docs: "https://docs.coingecko.com", botHint: "DreamCrypto", purpose: "Market-data research and analytics. No trading is implied by selecting this integration." },
  { id: "coinbase", category: "Market Data", name: "Coinbase Developer Platform", docs: "https://docs.cdp.coinbase.com", botHint: "DreamCrypto", purpose: "Plan authenticated digital-asset workflows subject to account permissions and risk controls." },
  { id: "alpaca", category: "Market Data", name: "Alpaca", docs: "https://docs.alpaca.markets", botHint: "DreamFinance", purpose: "Market-data and broker integration planning; live trading requires explicit authorization and controls." },
  { id: "hud", category: "Real Estate", name: "HUD Developer Resources", docs: "https://www.hud.gov/program_offices/cio/developer-resources", botHint: "DreamRealEstate", purpose: "Public housing and market-data research." },
  { id: "attom", category: "Real Estate", name: "ATTOM", docs: "https://api.developer.attomdata.com", botHint: "DreamRealEstate", purpose: "Property-data integration planning; subscription or credentials may be required." },
  { id: "openai", category: "AI / SaaS", name: "OpenAI API", docs: "https://platform.openai.com/docs", botHint: "CommandCore", purpose: "Model integration planning and authenticated AI workflows." },
  { id: "rapidapi", category: "AI / SaaS", name: "RapidAPI", docs: "https://docs.rapidapi.com", botHint: "DreamAIInfra", purpose: "Discover third-party APIs and evaluate them before connection." },
  { id: "stripe", category: "Payments", name: "Stripe", docs: "https://docs.stripe.com/api", botHint: "DreamPayments", purpose: "Payment-provider adapter candidate. Processing fees and provider requirements remain separate from Buddy software." },
  { id: "square", category: "Payments", name: "Square", docs: "https://developer.squareup.com/docs", botHint: "DreamPayments", purpose: "POS and payment-provider adapter candidate subject to merchant onboarding and provider requirements." },
];

const INTEGRATION_CATEGORIES = ["All", ...Array.from(new Set(REVENUE_INTEGRATIONS.map((item) => item.category)))];

const TASK_STAT_STYLES: Record<string, { card: string; value: string }> = {
  blue: { card: "border-blue-500/20 bg-blue-500/5", value: "text-blue-400" },
  green: { card: "border-green-500/20 bg-green-500/5", value: "text-green-400" },
  amber: { card: "border-amber-500/20 bg-amber-500/5", value: "text-amber-400" },
  red: { card: "border-red-500/20 bg-red-500/5", value: "text-red-400" },
};

function statusBadge(status: string) {
  if (status === "complete") return <Badge className="bg-green-500/15 text-green-400 border-green-500/30 text-[10px]"><CheckCircle2 className="h-3 w-3 mr-1" />Complete</Badge>;
  if (status === "running") return <Badge className="bg-blue-500/15 text-blue-400 border-blue-500/30 text-[10px]"><Loader2 className="h-3 w-3 mr-1 animate-spin" />Running</Badge>;
  if (status === "pending") return <Badge className="bg-amber-500/15 text-amber-400 border-amber-500/30 text-[10px]"><Clock className="h-3 w-3 mr-1" />Pending</Badge>;
  if (status === "failed") return <Badge className="bg-red-500/15 text-red-400 border-red-500/30 text-[10px]"><XCircle className="h-3 w-3 mr-1" />Failed</Badge>;
  if (status === "paused") return <Badge className="bg-slate-500/15 text-slate-400 border-slate-500/30 text-[10px]"><Shield className="h-3 w-3 mr-1" />Paused</Badge>;
  return <Badge className="text-[10px]">{status}</Badge>;
}

export default function ActionsPage() {
  const [, setLocation] = useLocation();
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState<"agents" | "tasks" | "repository" | "integrations" | "debug" | "ai-tools">("agents");
  const [botSearch, setBotSearch] = useState("");
  const [botDivision, setBotDivision] = useState("All");
  const [integrationCategory, setIntegrationCategory] = useState("All");
  const [integrationSearch, setIntegrationSearch] = useState("");
  const [selectedBotSlug, setSelectedBotSlug] = useState<string | undefined>();
  const [taskSearch, setTaskSearch] = useState("");
  const [activeTaskIds, setActiveTaskIds] = useState<Set<number>>(() => new Set());
  const setTaskActive = (id: number, active: boolean) => setActiveTaskIds((current) => {
    const next = new Set(current);
    if (active) next.add(id); else next.delete(id);
    return next;
  });

  const botsQ = useQuery<any[]>({ queryKey: ["/api/bots"], select: (d: any) => d });
  const tasksQ = useQuery<any[]>({ queryKey: ["/api/tasks"], refetchInterval: 10000 });
  const githubQ = useQuery<any>({ queryKey: ["/api/github/status"], retry: 1 });
  const pullsQ = useQuery<any>({ queryKey: ["/api/github/pulls"], retry: 1 });
  const repoTreeQ = useQuery<any>({ queryKey: ["/api/github/repo-tree"], retry: 1, enabled: activeTab === "repository" });
  const wfQ = useQuery<any>({ queryKey: ["/api/github/workflows"], retry: 1, enabled: activeTab === "repository" });

  const restartAll = useMutation({
    mutationFn: () => apiRequest("POST", "/api/tasks/restart-all", {}),
    onSuccess: (d: any) => {
      queryClient.invalidateQueries({ queryKey: ["/api/tasks"] });
      toast({ title: `✅ Restarted ${d.restarted} tasks`, description: "All tasks set back to pending" });
    },
    onError: (e: any) => toast({ title: "Restart failed", description: e.message, variant: "destructive" }),
  });

  const restartFailed = useMutation({
    mutationFn: () => apiRequest("POST", "/api/tasks/restart-failed", {}),
    onSuccess: (result: any) => {
      queryClient.invalidateQueries({ queryKey: ["/api/tasks"] });
      const restarted = Number(result?.restarted ?? 0);
      toast({ title: `Restarted ${restarted} failed task${restarted === 1 ? "" : "s"}`, description: restarted ? "The server atomically restarted only tasks that were still failed when the request ran." : "No tasks were still failed when the server processed the request." });
    },
    onError: (e: any) => toast({ title: "Failed-task restart failed", description: e.message, variant: "destructive" }),
  });

  const restartTask = useMutation({
    mutationFn: async (id: number) => {
      setTaskActive(id, true);
      return apiRequest("POST", `/api/tasks/${id}/restart`, {});
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["/api/tasks"] });
      toast({ title: "Task restarted" });
    },
    onError: (e: any) => toast({ title: "Restart failed", description: e.message, variant: "destructive" }),
    onSettled: (_data, _error, id) => setTaskActive(id, false),
  });

  const runTask = useMutation({
    mutationFn: async (id: number) => {
      setTaskActive(id, true);
      return apiRequest("POST", `/api/tasks/${id}/run`, {});
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["/api/tasks"] });
      toast({ title: "Task started!" });
    },
    onError: (e: any) => toast({ title: "Run failed", description: e.message, variant: "destructive" }),
    onSettled: (_data, _error, id) => setTaskActive(id, false),
  });

  // Buddy bot
  const bots: any[] = botsQ.data ?? [];
  const buddy = bots.find((b: any) => b.slug === "buddy-bot");
  const divisions = ["All", ...Array.from(new Set(bots.map((b: any) => b.division).filter(Boolean))).sort()];

  const filteredBots = bots.filter((b: any) => {
    const matchDiv = botDivision === "All" || b.division === botDivision;
    const matchSearch = !botSearch || b.displayName?.toLowerCase().includes(botSearch.toLowerCase()) || b.division?.toLowerCase().includes(botSearch.toLowerCase());
    return matchDiv && matchSearch;
  });

  const tasks: any[] = tasksQ.data ?? [];
  const failedTasks = tasks.filter((task: any) => task.status === "failed");
  const filteredTasks = tasks.filter((t: any) => !taskSearch || t.objective?.toLowerCase().includes(taskSearch.toLowerCase()) || t.division?.toLowerCase().includes(taskSearch.toLowerCase()));

  const filteredIntegrations = REVENUE_INTEGRATIONS.filter((item) => {
    const matchCategory = integrationCategory === "All" || item.category === integrationCategory;
    const searchable = `${item.name} ${item.category} ${item.purpose} ${item.botHint}`.toLowerCase();
    return matchCategory && (!integrationSearch || searchable.includes(integrationSearch.toLowerCase()));
  });

  const pulls: any[] = (pullsQ.data as any)?.pullRequests ?? [];
  const repoInfo = (githubQ.data as any)?.repo;
  const repoFiles: any[] = (repoTreeQ.data as any)?.tree ?? [];
  const runs: any[] = (wfQ.data as any)?.runs ?? [];

  const tabs = [
    { id: "agents", label: "Agents", icon: Bot, count: bots.length },
    { id: "tasks", label: "Tasks", icon: ListTodo, count: tasks.length },
    { id: "repository", label: "Repository", icon: Github, count: null },
    { id: "integrations", label: "Revenue Integrations", icon: DollarSign, count: REVENUE_INTEGRATIONS.length },
    { id: "ai-tools", label: "AI Tools", icon: ImageIcon, count: null },
    { id: "debug", label: "Debug & Fix", icon: Bug, count: tasks.filter(t => t.status === "failed").length || null },
  ] as const;

  return (
    <AppShell selectedBotSlug={selectedBotSlug} onBotChange={setSelectedBotSlug}>
      <Seo title="Actions & Agents — DreamCo Empire OS" description="Manage bots, tasks, repository status, and permission-gated revenue integration planning." />

      <div className="buddy-appear space-y-6">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4">
          <div>
            <h2 className="text-3xl md:text-4xl" data-testid="actions-title">Actions & Agents</h2>
            <p className="mt-1 text-muted-foreground">
              {bots.length} bots · {tasks.length} tasks · {REVENUE_INTEGRATIONS.length} integration candidates · Governed repository workspace
            </p>
          </div>
          <div className="flex gap-2 flex-wrap">
            {activeTab === "tasks" && (
              <Button
                onClick={() => restartAll.mutate()}
                disabled={restartAll.isPending}
                className="rounded-xl bg-gradient-to-r from-amber-600 to-orange-600 text-white shadow-md"
                data-testid="restart-all-btn"
              >
                {restartAll.isPending ? <><Loader2 className="h-4 w-4 mr-2 animate-spin" />Restarting...</> : <><RotateCcw className="h-4 w-4 mr-2" />Restart All Tasks</>}
              </Button>
            )}
            {activeTab === "agents" && (
              <Button
                onClick={() => setSelectedBotSlug("buddy-bot")}
                className="rounded-xl bg-gradient-to-r from-primary to-accent text-primary-foreground shadow-md"
                data-testid="connect-buddy-btn"
              >
                <BrainCircuit className="h-4 w-4 mr-2" />Connect to Buddy
              </Button>
            )}
          </div>
        </div>

        {/* Buddy Status Banner */}
        <Card className={cn("buddy-card rounded-2xl border p-4 flex flex-col sm:flex-row sm:items-center gap-4",
          buddy ? "border-primary/30 bg-primary/5" : "border-border/60")}>
          <div className="flex items-center gap-3 flex-1">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-primary/15 border border-primary/30">
              <BrainCircuit className="h-5 w-5 text-primary" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <p className="font-bold text-sm">Buddy Bot</p>
                <Badge className={cn("text-[10px]", buddy ? "bg-green-500/15 text-green-400 border-green-500/30" : "bg-amber-500/15 text-amber-400")}>
                  {buddy ? "● Connected" : "Loading..."}
                </Badge>
                <Badge className="bg-primary/15 text-primary border-primary/30 text-[10px]">ELITE</Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Master coder · 500+ libraries · Routes all coding tasks from 1,051 bots · {buddy?.division ?? "CommandCore"}
              </p>
            </div>
          </div>
          <div className="flex gap-2">
            <Link href={buddy ? `/bot/${buddy.id}` : "/bots"}>
              <Button size="sm" variant="outline" className="rounded-xl" data-testid="buddy-detail-btn">
                <Eye className="h-3.5 w-3.5 mr-1.5" />Profile
              </Button>
            </Link>
            <Button
              size="sm"
              className="rounded-xl bg-primary text-primary-foreground"
              onClick={() => setSelectedBotSlug("buddy-bot")}
              data-testid="buddy-chat-btn"
            >
              <BrainCircuit className="h-3.5 w-3.5 mr-1.5" />Chat with Buddy
            </Button>
          </div>
        </Card>

        {/* Tabs */}
        <div className="flex flex-wrap gap-2" data-testid="actions-tabs">
          {tabs.map(tab => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  "flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border transition-all",
                  activeTab === tab.id
                    ? "bg-primary text-primary-foreground border-primary shadow-sm"
                    : "bg-card/60 border-border/60 text-muted-foreground hover:text-foreground hover:bg-card"
                )}
                data-testid={`tab-${tab.id}`}
              >
                <Icon className="h-4 w-4" />
                {tab.label}
                {tab.count !== null && tab.count > 0 && (
                  <span className={cn("text-[10px] px-1.5 py-0.5 rounded-full font-mono",
                    activeTab === tab.id ? "bg-white/20" : "bg-muted text-muted-foreground"
                  )}>{tab.count}</span>
                )}
              </button>
            );
          })}
        </div>

        {/* ═══════════════ AGENTS TAB ═══════════════ */}
        {activeTab === "agents" && (
          <div className="space-y-4">
            {/* Filters */}
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search bots..."
                  value={botSearch}
                  onChange={e => setBotSearch(e.target.value)}
                  className="pl-9 rounded-xl border-border/60"
                  data-testid="bot-search"
                />
              </div>
              <div className="flex gap-2 flex-wrap max-h-32 overflow-y-auto">
                {divisions.map(div => (
                  <button
                    key={div}
                    onClick={() => setBotDivision(div)}
                    className={cn("px-3 py-1.5 rounded-lg text-xs font-medium border transition-all",
                      botDivision === div ? "bg-primary text-primary-foreground border-primary" : "bg-card/60 border-border/60 text-muted-foreground hover:text-foreground"
                    )}
                    data-testid={`division-filter-${div}`}
                  >
                    {div}
                  </button>
                ))}
              </div>
            </div>

            {botsQ.isLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                {Array.from({ length: 9 }).map((_, i) => <Skeleton key={i} className="h-24 rounded-2xl" />)}
              </div>
            ) : botsQ.isError ? (
              <Card className="buddy-card rounded-2xl border border-border/60 p-8 text-center space-y-3">
                <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                <p className="text-sm text-muted-foreground">Bot registry request failed. No empty-state result is being inferred.</p>
                <Button size="sm" variant="outline" onClick={() => botsQ.refetch()}>Retry bot registry</Button>
              </Card>
            ) : bots.length === 0 ? (
              <Card className="buddy-card rounded-2xl border border-border/60 p-8 text-center">
                <p className="text-sm text-muted-foreground">The bot registry returned no profiles.</p>
                <Button size="sm" variant="outline" onClick={() => botsQ.refetch()}>Refresh registry</Button>
              </Card>
            ) : filteredBots.length === 0 ? (
              <Card className="buddy-card rounded-2xl border border-border/60 p-8 text-center">
                <p className="text-sm text-muted-foreground">No bots match the selected division and search.</p>
                <Button size="sm" variant="outline" onClick={() => { setBotDivision("All"); setBotSearch(""); }}>Clear filters</Button>
              </Card>
            ) : (
              <>
                <p className="text-xs text-muted-foreground">{filteredBots.length} bots shown</p>
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3" data-testid="bots-grid">
                  {filteredBots.slice(0, 60).map((bot: any) => {
                    const isBuddy = bot.slug === "buddy-bot";
                    return (
                      <Card
                        key={bot.id}
                        className={cn("buddy-card rounded-2xl border p-4 flex flex-col gap-2 group hover:shadow-md transition-all cursor-pointer",
                          isBuddy ? "border-primary/40 bg-primary/8" : "border-border/60"
                        )}
                        data-testid={`bot-card-${bot.slug}`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-2 min-w-0">
                            <span className={cn("inline-flex h-7 w-7 items-center justify-center rounded-lg flex-shrink-0",
                              isBuddy ? "bg-primary/20 border border-primary/30" : "bg-muted/40 border border-border/50"
                            )}>
                              {isBuddy ? <BrainCircuit className="h-3.5 w-3.5 text-primary" /> : <Bot className="h-3.5 w-3.5 text-muted-foreground" />}
                            </span>
                            <div className="min-w-0">
                              <p className="font-semibold text-sm truncate">{bot.displayName}</p>
                              <p className="text-[10px] text-muted-foreground">{bot.division}</p>
                            </div>
                          </div>
                          <div className="flex gap-1 flex-shrink-0">
                            <Badge className={cn("text-[10px]",
                              bot.tier === "elite" ? "bg-primary/15 text-primary border-primary/30" :
                              bot.tier === "enterprise" ? "bg-violet-500/15 text-violet-400 border-violet-500/30" :
                              bot.tier === "pro" ? "bg-blue-500/15 text-blue-400 border-blue-500/30" :
                              "bg-muted text-muted-foreground border-border/50"
                            )}>{bot.tier ?? "free"}</Badge>
                          </div>
                        </div>
                        <p className="text-[11px] text-muted-foreground line-clamp-2 flex-1">{bot.description}</p>
                        <div className="flex gap-1.5 mt-1">
                          <Button
                            size="sm"
                            variant="outline"
                            className="rounded-lg h-7 text-[11px] flex-1"
                            onClick={() => setSelectedBotSlug(bot.slug)}
                            data-testid={`chat-bot-${bot.slug}`}
                          >
                            Chat
                          </Button>
                          <Link href={`/bot/${bot.id}`}>
                            <Button size="sm" variant="ghost" className="rounded-lg h-7 w-7 p-0" data-testid={`open-bot-${bot.slug}`}>
                              <ChevronRight className="h-3.5 w-3.5" />
                            </Button>
                          </Link>
                        </div>
                      </Card>
                    );
                  })}
                </div>
                {filteredBots.length > 60 && (
                  <div className="text-center pt-2">
                    <Link href="/bots">
                      <Button variant="outline" className="rounded-xl" data-testid="view-all-bots-btn">
                        View all {filteredBots.length} bots <ArrowRight className="h-4 w-4 ml-2" />
                      </Button>
                    </Link>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* ═══════════════ TASKS TAB ═══════════════ */}
        {activeTab === "tasks" && (
          <div className="space-y-4">
            {/* Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {[
                { label: "Total Tasks", val: tasks.length, color: "blue" },
                { label: "Running", val: tasks.filter(t => t.status === "running").length, color: "green" },
                { label: "Pending", val: tasks.filter(t => t.status === "pending").length, color: "amber" },
                { label: "Failed", val: tasks.filter(t => t.status === "failed").length, color: "red" },
              ].map(s => (
                <Card key={s.label} className={cn("buddy-card rounded-2xl border p-4 text-center", TASK_STAT_STYLES[s.color].card)}>
                  <p className={cn("text-2xl font-black", TASK_STAT_STYLES[s.color].value)}>{s.val}</p>
                  <p className="text-xs text-muted-foreground mt-1">{s.label}</p>
                </Card>
              ))}
            </div>

            <div className="flex gap-3 items-center">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input placeholder="Search tasks..." value={taskSearch} onChange={e => setTaskSearch(e.target.value)} className="pl-9 rounded-xl border-border/60" data-testid="task-search" />
              </div>
              <Button onClick={() => restartAll.mutate()} disabled={restartAll.isPending} variant="outline" className="rounded-xl" data-testid="restart-all-btn-2">
                {restartAll.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <RotateCcw className="h-4 w-4 mr-2" />}
                Restart All
              </Button>
            </div>

            {tasksQ.isLoading ? (
              <div className="space-y-3">{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-20 rounded-2xl" />)}</div>
            ) : tasksQ.isError ? (
              <Card className="buddy-card rounded-2xl border border-border/60 p-8 text-center space-y-3">
                <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                <p className="text-sm text-muted-foreground">Tasks API request failed. No empty-task result is being inferred.</p>
                <Button size="sm" variant="outline" onClick={() => tasksQ.refetch()}>Retry tasks</Button>
              </Card>
            ) : filteredTasks.length === 0 ? (
              <Card className="buddy-card rounded-2xl border border-border/60 p-12 text-center">
                <ListTodo className="h-8 w-8 text-muted-foreground/40 mx-auto mb-3" />
                <p className="text-sm text-muted-foreground">{tasks.length === 0 ? "The Tasks API returned no tasks." : "No tasks match the selected search."}</p>
                <Link href="/orchestration">
                  <Button className="mt-4 rounded-xl" data-testid="create-task-btn"><Plus className="h-4 w-4 mr-2" />Create Task</Button>
                </Link>
              </Card>
            ) : (
              <div className="space-y-2" data-testid="tasks-list">
                {filteredTasks.map((task: any) => (
                  <Card key={task.id} className="buddy-card rounded-2xl border border-border/60 p-4" data-testid={`task-card-${task.id}`}>
                    <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          {statusBadge(task.status)}
                          {task.division && <Badge variant="outline" className="text-[10px]">{task.division}</Badge>}
                          {task.autonomyMode && <Badge variant="outline" className="text-[10px]">{task.autonomyMode}</Badge>}
                        </div>
                        <p className="font-medium text-sm mt-1 line-clamp-2">{task.objective}</p>
                        <p className="text-[10px] text-muted-foreground mt-0.5">
                          ID #{task.id} · Priority {task.priority ?? 0} · Created {task.createdAt ? new Date(task.createdAt).toLocaleDateString() : "—"}
                        </p>
                      </div>
                      <div className="flex gap-2 flex-shrink-0">
                        <Button
                          size="sm"
                          variant="outline"
                          className="rounded-lg h-8"
                          onClick={() => restartTask.mutate(task.id)}
                          disabled={activeTaskIds.has(task.id) || restartFailed.isPending}
                          data-testid={`restart-task-${task.id}`}
                        >
                          {activeTaskIds.has(task.id) ? <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5 mr-1" />}{activeTaskIds.has(task.id) ? "Restarting" : "Restart"}
                        </Button>
                        {task.status !== "running" && (
                          <Button
                            size="sm"
                            className="rounded-lg h-8 bg-primary text-primary-foreground"
                            onClick={() => runTask.mutate(task.id)}
                            disabled={activeTaskIds.has(task.id)}
                            data-testid={`run-task-${task.id}`}
                          >
                            <Play className="h-3.5 w-3.5 mr-1" />Run
                          </Button>
                        )}
                      </div>
                    </div>
                  </Card>
                ))}
              </div>
            )}

            <div className="flex justify-center pt-2">
              <Link href="/orchestration">
                <Button variant="outline" className="rounded-xl" data-testid="orchestration-link">
                  Full Task Manager <ArrowRight className="h-4 w-4 ml-2" />
                </Button>
              </Link>
            </div>
          </div>
        )}

        {/* ═══════════════ REPOSITORY TAB ═══════════════ */}
        {activeTab === "repository" && (
          <div className="space-y-4">
            {/* Repo header */}
            <Card className="buddy-card rounded-2xl border border-border/60 p-5">
              <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                <div className="flex items-center gap-3">
                  <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-muted/40 border border-border/50">
                    <Github className="h-5 w-5" />
                  </span>
                  <div>
                    <p className="font-bold">{repoInfo?.name ?? "DreamCo-Technologies/Dreamcobots"}</p>
                    <p className="text-xs text-muted-foreground">{repoInfo?.description ?? (githubQ.isLoading ? "Checking GitHub connection..." : githubQ.isError ? "GitHub status request failed" : "Repository status unavailable")}</p>
                    {repoInfo && (
                      <div className="flex items-center gap-3 mt-1">
                        <span className="flex items-center gap-1 text-xs text-muted-foreground"><Star className="h-3 w-3" />{repoInfo.stars}</span>
                        <span className="flex items-center gap-1 text-xs text-muted-foreground"><GitBranch className="h-3 w-3" />{repoInfo.defaultBranch}</span>
                      </div>
                    )}
                  </div>
                </div>
                <div className="flex gap-2">
                  <a href="https://github.com/DreamCo-Technologies/Dreamcobots" target="_blank" rel="noreferrer">
                    <Button variant="outline" size="sm" className="rounded-xl" data-testid="open-github-btn"><ExternalLink className="h-3.5 w-3.5 mr-1.5" />Open on GitHub</Button>
                  </a>
                  <a href="https://github.com/DreamCo-Technologies/Dreamcobots/actions" target="_blank" rel="noreferrer">
                    <Button variant="outline" size="sm" className="rounded-xl" data-testid="open-actions-btn"><Activity className="h-3.5 w-3.5 mr-1.5" />Actions</Button>
                  </a>
                </div>
              </div>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {/* Pull Requests */}
              <Card className="buddy-card rounded-2xl border border-border/60 p-5">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <GitPullRequest className="h-4 w-4 text-primary" />
                    <span className="font-semibold text-sm">Pull Requests</span>
                    {pulls.length > 0 && <Badge className="text-[10px] bg-primary/15 text-primary border-primary/30">{pulls.length}</Badge>}
                  </div>
                  <Button variant="ghost" size="icon" className="h-7 w-7 rounded-lg" onClick={() => pullsQ.refetch()} disabled={pullsQ.isFetching} data-testid="refresh-pulls-btn">
                    <RefreshCw className="h-3.5 w-3.5" />
                  </Button>
                </div>
                {pullsQ.isLoading ? (
                  <div className="space-y-2">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-14 rounded-xl" />)}</div>
                ) : pullsQ.isError ? (
                  <div className="text-center py-6 space-y-2">
                    <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                    <p className="text-sm text-muted-foreground">Pull request request failed</p>
                    <Button size="sm" variant="outline" onClick={() => pullsQ.refetch()}>Retry pull requests</Button>
                  </div>
                ) : githubQ.isLoading ? (
                  <p className="text-sm text-muted-foreground text-center py-6">Checking GitHub connection…</p>
                ) : githubQ.isError ? (
                  <div className="text-center py-6 space-y-2">
                    <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                    <p className="text-sm text-muted-foreground">GitHub connection status unavailable</p>
                    <Button size="sm" variant="outline" onClick={() => githubQ.refetch()}>Retry connection check</Button>
                  </div>
                ) : (githubQ.data as any)?.connected === false ? (
                  <div className="text-center py-6 space-y-2">
                    <Github className="h-7 w-7 text-muted-foreground/40 mx-auto" />
                    <p className="text-sm text-muted-foreground">GitHub is not connected</p>
                    <p className="text-xs text-muted-foreground">Add GITHUB_TOKEN as a backend secret reference</p>
                  </div>
                ) : pulls.length === 0 ? (
                  <div className="text-center py-6">
                    <CheckCheck className="h-7 w-7 text-green-400 mx-auto mb-2" />
                    <p className="text-sm text-muted-foreground">No open pull requests</p>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {pulls.map((pr: any) => (
                      <a key={pr.id} href={pr.url} target="_blank" rel="noreferrer" className="block" data-testid={`pr-${pr.number ?? pr.id}`}>
                        <div className="flex items-start gap-3 p-3 rounded-xl border border-border/50 bg-muted/20 hover:bg-muted/40 transition-colors">
                          <GitPullRequest className={cn("h-4 w-4 mt-0.5 flex-shrink-0", pr.state === "open" ? "text-green-400" : "text-red-400")} />
                          <div className="min-w-0 flex-1">
                            <p className="text-sm font-medium truncate">{pr.title}</p>
                            <p className="text-[10px] text-muted-foreground">#{pr.number ?? pr.id} by {pr.author} · {pr.state}</p>
                          </div>
                          <ExternalLink className="h-3 w-3 text-muted-foreground/50 flex-shrink-0 mt-1" />
                        </div>
                      </a>
                    ))}
                  </div>
                )}
              </Card>

              {/* Recent Workflow Runs */}
              <Card className="buddy-card rounded-2xl border border-border/60 p-5">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Activity className="h-4 w-4 text-violet-400" />
                    <span className="font-semibold text-sm">Recent Workflow Runs</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button variant="ghost" size="icon" className="h-7 w-7 rounded-lg" onClick={() => wfQ.refetch()} disabled={wfQ.isFetching} data-testid="refresh-runs-btn"><RefreshCw className="h-3.5 w-3.5" /></Button>
                    <a href="https://github.com/DreamCo-Technologies/Dreamcobots/actions" target="_blank" rel="noreferrer">
                      <Button variant="ghost" size="sm" className="h-7 rounded-lg text-xs" data-testid="view-all-runs-btn"><ExternalLink className="h-3 w-3 mr-1" />View All</Button>
                    </a>
                  </div>
                </div>
                {wfQ.isLoading ? (
                  <div className="space-y-2">{Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-14 rounded-xl" />)}</div>
                ) : wfQ.isError ? (
                  <div className="text-center py-6 space-y-2">
                    <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                    <p className="text-sm text-muted-foreground">Workflow runs could not be loaded</p>
                    <Button size="sm" variant="outline" onClick={() => wfQ.refetch()}>Retry workflow runs</Button>
                  </div>
                ) : githubQ.data?.connected === false ? (
                  <p className="text-sm text-muted-foreground text-center py-6">GitHub is not connected; add a backend token reference to load workflow runs.</p>
                ) : runs.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-6">No workflow runs were returned for this repository.</p>
                ) : (
                  <div className="space-y-2">
                    {runs.slice(0, 8).map((run: any) => (
                      <a key={run.id} href={run.html_url} target="_blank" rel="noreferrer" data-testid={`run-${run.id}`}>
                        <div className="flex items-center gap-3 p-3 rounded-xl border border-border/50 bg-muted/20 hover:bg-muted/40 transition-colors">
                          <span className={cn("h-2.5 w-2.5 rounded-full flex-shrink-0",
                            run.conclusion === "success" ? "bg-green-400" :
                            run.conclusion === "failure" ? "bg-red-400" :
                            run.status === "in_progress" ? "bg-amber-400 animate-pulse" : "bg-muted-foreground/40"
                          )} />
                          <div className="min-w-0 flex-1">
                            <p className="text-sm font-medium truncate">{run.name}</p>
                            <p className="text-[10px] text-muted-foreground">{run.conclusion ?? run.status} · {run.created_at ? new Date(run.created_at).toLocaleDateString() : ""}</p>
                          </div>
                          <ExternalLink className="h-3 w-3 text-muted-foreground/50 flex-shrink-0" />
                        </div>
                      </a>
                    ))}
                  </div>
                )}
              </Card>
            </div>

            {/* Repo File Tree */}
            <Card className="buddy-card rounded-2xl border border-border/60 p-5">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <FolderOpen className="h-4 w-4 text-amber-400" />
                  <span className="font-semibold text-sm">Repository Files Tracked</span>
                  {repoFiles.length > 0 && <Badge className="text-[10px] bg-amber-500/15 text-amber-400 border-amber-500/30">{repoFiles.length} files</Badge>}
                </div>
                <div className="flex items-center gap-1">
                  <Button variant="ghost" size="icon" className="h-7 w-7 rounded-lg" onClick={() => repoTreeQ.refetch()} disabled={repoTreeQ.isFetching} data-testid="refresh-repo-tree-btn"><RefreshCw className="h-3.5 w-3.5" /></Button>
                  <a href="https://github.com/DreamCo-Technologies/Dreamcobots/tree/main" target="_blank" rel="noreferrer">
                    <Button variant="ghost" size="sm" className="h-7 rounded-lg text-xs" data-testid="browse-repo-btn"><ExternalLink className="h-3 w-3 mr-1" />Browse</Button>
                  </a>
                </div>
              </div>
              {repoTreeQ.isLoading ? (
                <div className="space-y-1">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-8 rounded-lg" />)}</div>
              ) : repoTreeQ.isError ? (
                <div className="text-center py-6 space-y-2">
                  <AlertCircle className="h-7 w-7 text-amber-400 mx-auto" />
                  <p className="text-sm text-muted-foreground">Repository file tree request failed</p>
                  <Button size="sm" variant="outline" onClick={() => repoTreeQ.refetch()}>Retry file tree</Button>
                </div>
              ) : githubQ.data?.connected === false ? (
                <div className="text-center py-6 space-y-2">
                  <Github className="h-7 w-7 text-muted-foreground/40 mx-auto" />
                  <p className="text-sm text-muted-foreground">GitHub is not connected; add a backend token reference to browse files.</p>
                </div>
              ) : repoFiles.length === 0 ? (
                <div className="text-center py-6 space-y-2">
                  <FileCode className="h-7 w-7 text-muted-foreground/40 mx-auto" />
                  <p className="text-sm text-muted-foreground">
                    {(githubQ.data as any)?.connected === false ? "GitHub token required to browse files" : "Repository file tree unavailable"}
                  </p>
                  <div className="flex flex-wrap gap-2 justify-center">
                    {["bots/", "python_bots/", "java_bots/", "empire-os/", "workflows/"].map(f => (
                      <a key={f} href={`https://github.com/DreamCo-Technologies/Dreamcobots/tree/main/${f}`} target="_blank" rel="noreferrer">
                        <Badge variant="outline" className="cursor-pointer hover:bg-muted/50 transition-colors text-xs">{f}</Badge>
                      </a>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-1 max-h-80 overflow-y-auto">
                  {repoFiles.slice(0, 120).map((f: any) => (
                    <a key={f.path} href={f.html_url ?? `https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/${f.path}`} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 px-2 py-1.5 rounded-lg hover:bg-muted/40 transition-colors group" data-testid={`file-${f.path?.replace(/\//g, "-")}`}>
                      {f.type === "tree" ? <FolderOpen className="h-3.5 w-3.5 text-amber-400 flex-shrink-0" /> : <FileCode className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />}
                      <span className="text-xs truncate group-hover:text-primary transition-colors">{f.path}</span>
                    </a>
                  ))}
                </div>
              )}
            </Card>
          </div>
        )}

        {/* ═══════════════ REVENUE INTEGRATIONS TAB ═══════════════ */}
        {activeTab === "integrations" && (
          <div className="space-y-4">
            <Card className="buddy-card rounded-2xl border border-primary/20 bg-primary/5 p-4"><p className="font-bold text-sm">Revenue integrations are references, not automatic connections</p><p className="text-xs text-muted-foreground mt-1">Selecting an integration opens Buddy for planning. External accounts, credentials, approvals, costs, legal requirements, and platform rules still apply. No revenue amount is guaranteed.</p></Card>
            <div className="flex flex-col gap-3"><div className="relative"><Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" /><Input className="pl-9 rounded-xl" placeholder="Search integrations..." value={integrationSearch} onChange={(event) => setIntegrationSearch(event.target.value)} /></div><div className="flex gap-2 flex-wrap">{INTEGRATION_CATEGORIES.map((category) => <button key={category} onClick={() => setIntegrationCategory(category)} className={cn("px-3 py-1.5 rounded-lg text-xs border", integrationCategory === category ? "bg-primary text-primary-foreground border-primary" : "bg-card border-border/60 text-muted-foreground")}>{category}</button>)}</div></div>
            <h2 className="text-lg font-bold">Revenue Provider Candidates</h2>
            <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">{filteredIntegrations.map((item) => <Card key={item.id} className="buddy-card rounded-2xl border border-border/60 p-4"><div className="flex items-start justify-between gap-2"><div><p className="font-bold text-sm">{item.name}</p><Badge variant="outline" className="text-[9px] mt-1">{item.category}</Badge></div><a href={item.docs} target="_blank" rel="noreferrer" aria-label={`Open ${item.name} documentation`}><Button variant="ghost" size="icon" className="h-7 w-7"><ExternalLink className="h-3.5 w-3.5" /><span className="sr-only">Open docs</span></Button></a></div><p className="text-[11px] text-muted-foreground mt-3 min-h-12">{item.purpose}</p><div className="flex items-center justify-between gap-2 mt-3"><span className="text-[10px] text-muted-foreground flex items-center gap-1"><Bot className="h-3 w-3" />Suggested: {item.botHint}</span><Button size="sm" className="rounded-lg h-8 text-[11px]" onClick={() => { const suggested = bots.find((bot: any) => bot.division === item.botHint || bot.displayName?.includes(item.botHint)) || buddy; if (suggested) setSelectedBotSlug(suggested.slug); toast({ title: `Planning ${item.name}`, description: "Buddy opened for setup planning. This does not connect or authorize the external service." }); }} disabled={!buddy && bots.length === 0}>Plan with Buddy</Button></div></Card>)}</div>
          </div>
        )}

        {activeTab === "ai-tools" && (
          <div className="space-y-4">
            <div>
              <h3 className="text-lg font-semibold">AI Tools</h3>
              <p className="text-sm text-muted-foreground mt-0.5">Generate images and media using the Empire OS AI stack.</p>
            </div>
            <div className="max-w-xl">
              <ImageGeneratorPanel />
            </div>
          </div>
        )}

        {/* ═══════════════ DEBUG TAB ═══════════════ */}
        {activeTab === "debug" && (
          <div className="space-y-4">
            {/* Failed tasks */}
            <Card className="buddy-card rounded-2xl border border-red-500/20 bg-red-500/5 p-5">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <XCircle className="h-4 w-4 text-red-400" />
                  <span className="font-semibold text-sm text-red-400">Failed / Blocked Tasks</span>
                  <Badge className="bg-red-500/15 text-red-400 border-red-500/30 text-[10px]">{tasks.filter(t => t.status === "failed").length}</Badge>
                </div>
                <Button
                  size="sm"
                  onClick={() => restartFailed.mutate()}
                  disabled={restartFailed.isPending || failedTasks.length === 0}
                  className="rounded-xl bg-red-600 text-white hover:bg-red-700"
                  data-testid="restart-failed-btn"
                >
                  {restartFailed.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5 mr-1" />}
                  Restart All Failed
                </Button>
              </div>
              {tasks.filter(t => t.status === "failed").length === 0 ? (
                <div className="text-center py-6">
                  <CheckCircle2 className="h-8 w-8 text-green-400 mx-auto mb-2" />
                  <p className="text-sm text-green-400 font-medium">All tasks healthy — no failures</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {tasks.filter(t => t.status === "failed").map((task: any) => (
                    <div key={task.id} className="flex items-center gap-3 p-3 rounded-xl border border-red-500/20 bg-red-500/5">
                      <XCircle className="h-4 w-4 text-red-400 flex-shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">{task.objective}</p>
                        <p className="text-[10px] text-muted-foreground">{task.division} · #{task.id}</p>
                      </div>
                      <Button size="sm" variant="outline" className="rounded-lg h-7 border-red-500/30 text-red-400 hover:bg-red-500/10" onClick={() => restartTask.mutate(task.id)} disabled={activeTaskIds.has(task.id) || restartFailed.isPending} data-testid={`restart-failed-${task.id}`}>
                        {activeTaskIds.has(task.id) ? <Loader2 className="h-3 w-3 mr-1 animate-spin" /> : <RotateCcw className="h-3 w-3 mr-1" />}{activeTaskIds.has(task.id) ? "Restarting" : "Restart"}
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* GitHub connection status */}
            <Card className="buddy-card rounded-2xl border border-border/60 p-5">
              <div className="flex items-center justify-between mb-3">
                <p className="font-semibold text-sm flex items-center gap-2"><Github className="h-4 w-4" />GitHub Connection Status</p>
                <Button variant="ghost" size="icon" className="h-7 w-7 rounded-lg" onClick={() => githubQ.refetch()} disabled={githubQ.isFetching} data-testid="refresh-github-status-btn"><RefreshCw className="h-3.5 w-3.5" /></Button>
              </div>
              <div className="space-y-2">
                {[
                  { label: "Repo Access", ok: (githubQ.data as any)?.connected === true, pending: githubQ.isLoading, detail: githubQ.isLoading ? "Checking connection…" : githubQ.isError ? "Connection status request failed" : (githubQ.data as any)?.repo?.name ?? ((githubQ.data as any)?.connected ? "Connected" : "Not connected") },
                  { label: "GitHub Token", ok: (githubQ.data as any)?.tokenValid !== false && (githubQ.data as any)?.connected === true, pending: githubQ.isLoading, detail: githubQ.isLoading ? "Checking token…" : githubQ.isError ? "Token status unavailable" : (githubQ.data as any)?.connected ? ((githubQ.data as any)?.tokenValid === false ? "Token rejected" : "Valid") : "Add GITHUB_TOKEN as a backend secret reference" },
                  { label: "Buddy Bot", ok: !!buddy, pending: botsQ.isLoading, detail: botsQ.isLoading ? "Loading bot registry…" : botsQ.isError ? "Bot registry request failed" : buddy ? "Loaded in registry" : "Buddy bot not found in registry" },
                  { label: "Tasks API", ok: !tasksQ.isError && !tasksQ.isLoading, pending: tasksQ.isLoading, detail: tasksQ.isLoading ? "Checking tasks…" : tasksQ.isError ? "Tasks request failed" : `${tasks.length} tasks loaded` },
                ].map(item => (
                  <div key={item.label} className="flex items-center gap-3 p-3 rounded-xl border border-border/50 bg-muted/20">
                    {item.pending ? <Loader2 className="h-4 w-4 text-muted-foreground animate-spin flex-shrink-0" /> : item.ok ? <CheckCircle2 className="h-4 w-4 text-green-400 flex-shrink-0" /> : <AlertCircle className="h-4 w-4 text-amber-400 flex-shrink-0" />}
                    <div className="flex-1">
                      <p className="text-sm font-medium">{item.label}</p>
                      <p className="text-[10px] text-muted-foreground">{item.detail}</p>
                    </div>
                    <Badge className={cn("text-[10px]", item.ok ? "bg-green-500/15 text-green-400 border-green-500/30" : "bg-amber-500/15 text-amber-400 border-amber-500/30")}>
                      {item.pending ? "Checking" : item.ok ? "OK" : "Fix needed"}
                    </Badge>
                  </div>
                ))}
              </div>
            </Card>

            <div className="flex gap-3 flex-wrap">
              <Link href="/debug">
                <Button className="rounded-xl" data-testid="open-debug-btn"><Bug className="h-4 w-4 mr-2" />Full Debug Intelligence</Button>
              </Link>
              <Link href="/bot-activity">
                <Button variant="outline" className="rounded-xl" data-testid="open-command-center-btn"><Activity className="h-4 w-4 mr-2" />Command Center</Button>
              </Link>
              <Link href="/sandbox">
                <Button variant="outline" className="rounded-xl" data-testid="open-sandbox-btn"><Code className="h-4 w-4 mr-2" />Sandbox Factory</Button>
              </Link>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
