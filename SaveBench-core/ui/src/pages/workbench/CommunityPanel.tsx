import { useCallback, useEffect, useState } from "react";
import {
  KeyRound, LogOut, MessageSquare, RefreshCw, Search, Share2,
  ThumbsDown, ThumbsUp, Trash2, Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input, Select, Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError, type GarageState } from "@/lib/garage-api";

type CommunityItem = {
  id: string;
  title?: string;
  body?: string;
  author?: string;
  tags?: string[];
  sha256?: string;
  size?: number;
  votes?: number;
  up?: number;
  down?: number;
  doctorOk?: boolean;
  completion?: number;
  cars?: number;
};

type CommentItem = { n?: number; author?: string; body?: string; mine?: boolean; createdAt?: number };

export function CommunityPanel({
  state,
  selectedSlot,
}: {
  state: GarageState | null;
  selectedSlot: string;
}) {
  const { push } = useToast();
  const [signedIn, setSignedIn] = useState(false);
  const [items, setItems] = useState<CommunityItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [sort, setSort] = useState("new");
  const [query, setQuery] = useState("");
  const [authOpen, setAuthOpen] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [createAcct, setCreateAcct] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [shareTitle, setShareTitle] = useState("");
  const [shareBody, setShareBody] = useState("");
  const [shareTags, setShareTags] = useState("");
  const [friendCode, setFriendCode] = useState("");
  const [createdFriendCode, setCreatedFriendCode] = useState("");
  const [preview, setPreview] = useState<{ id: string; report: unknown } | null>(null);
  const [activeComments, setActiveComments] = useState<{ id: string; list: CommentItem[]; text: string } | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [status, list] = await Promise.all([
        apiJson<{ signedIn?: boolean }>("/api/sb/astraxo/community/status"),
        apiJson<{ items?: CommunityItem[]; saves?: CommunityItem[] }>("/api/sb/astraxo/community/list", {
          body: { sort, q: query.trim(), offset: 0 },
        }),
      ]);
      setSignedIn(Boolean(status.signedIn));
      setItems(Array.isArray(list.items) ? list.items : Array.isArray(list.saves) ? list.saves : []);
    } catch (reason) {
      setError(friendlyError(reason).text);
    } finally {
      setLoading(false);
    }
  }, [sort, query]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadList();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadList]);

  const handleAuth = async () => {
    try {
      await apiJson("/api/sb/astraxo/community/signin", {
        body: { username: username.trim(), password, create: createAcct },
      });
      setSignedIn(true);
      setAuthOpen(false);
      setPassword("");
      push(createAcct ? "Community account created." : "Signed in to Community Saves.", "success");
      await loadList();
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  const handleSignOut = async () => {
    await apiJson("/api/sb/astraxo/community/signout", { body: {} }).catch(() => null);
    setSignedIn(false);
    push("Signed out of Community Saves.", "info");
  };

  const handleShare = async () => {
    if (!selectedSlot) {
      push("Select a decrypted save slot first.", "warn");
      return;
    }
    try {
      const result = await apiJson<{ id?: string }>("/api/sb/astraxo/community/share", {
        body: {
          slot: selectedSlot,
          title: shareTitle.trim(),
          body: shareBody.trim(),
          tags: shareTags.split(",").map((t) => t.trim()).filter(Boolean),
        },
      });
      setShareOpen(false);
      setShareTitle("");
      setShareBody("");
      setShareTags("");
      push(`Shared save${result.id ? ` (${result.id})` : ""}.`, "success");
      await loadList();
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  const openComments = async (id: string) => {
    try {
      const result = await apiJson<{ comments?: CommentItem[]; items?: CommentItem[] }>(
        "/api/sb/astraxo/community/comments",
        { body: { id, offset: 0 } },
      );
      setActiveComments({ id, list: result.comments || result.items || [], text: "" });
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  const postComment = async () => {
    if (!activeComments || !activeComments.text.trim()) return;
    try {
      await apiJson("/api/sb/astraxo/community/comment", {
        body: { id: activeComments.id, body: activeComments.text.trim() },
      });
      push("Comment posted.", "success");
      await openComments(activeComments.id);
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <Badge variant={signedIn ? "good" : "outline"}>{signedIn ? "Signed in" : "Browsing"}</Badge>
          <span className="text-muted-foreground">Credentials stay in memory only for this session.</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {signedIn ? (
            <>
              <Button size="sm" variant="default" disabled={!selectedSlot} onClick={() => setShareOpen(true)}>
                <Share2 className="size-3.5" /> Share current save
              </Button>
              <Button size="sm" variant="ghost" onClick={() => void handleSignOut()}>
                <LogOut className="size-3.5" /> Sign out
              </Button>
            </>
          ) : (
            <Button size="sm" variant="secondary" onClick={() => setAuthOpen(true)}>
              <KeyRound className="size-3.5" /> Sign in / Join
            </Button>
          )}
        </div>
      </div>

      {/* Friend code sharing */}
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3 md:grid-cols-2">
        <div className="grid gap-2">
          <strong className="text-foreground">Private friend code</strong>
          <div className="flex flex-wrap gap-2">
            <Input
              placeholder="Paste friend code…"
              value={friendCode}
              onChange={(e) => setFriendCode(e.target.value)}
              className="h-8 flex-1 text-xs"
            />
            <Button
              size="sm"
              variant="secondary"
              disabled={!friendCode.trim() || !selectedSlot || !state?.selectionId}
              onClick={async () => {
                try {
                  await apiJson("/api/sb/astraxo/community/friend/load", {
                    body: { code: friendCode.trim(), targetSlot: selectedSlot, selectionId: state?.selectionId },
                  });
                  push("Loaded friend save into selected slot.", "success");
                } catch (reason) {
                  push(friendlyError(reason).text, "error");
                }
              }}
            >
              Load
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={!friendCode.trim()}
              onClick={async () => {
                try {
                  await apiJson("/api/sb/astraxo/community/friend/revoke", { body: { code: friendCode.trim() } });
                  push("Revoked friend code.", "info");
                } catch (reason) {
                  push(friendlyError(reason).text, "error");
                }
              }}
            >
              Revoke
            </Button>
          </div>
        </div>
        <div className="grid content-start gap-2">
          <strong className="text-foreground">Share selected slot privately</strong>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={!selectedSlot || !signedIn}
              onClick={async () => {
                try {
                  const res = await apiJson<{ code?: string }>("/api/sb/astraxo/community/friend/share", {
                    body: { slot: selectedSlot },
                  });
                  setCreatedFriendCode(res.code || "");
                  push("Created private friend code.", "success");
                } catch (reason) {
                  push(friendlyError(reason).text, "error");
                }
              }}
            >
              <Upload className="size-3.5" /> Create friend code
            </Button>
            {createdFriendCode ? (
              <code className="rounded bg-card px-2 py-1 font-mono text-foreground">{createdFriendCode}</code>
            ) : null}
          </div>
        </div>
      </div>

      {/* Browse / Search */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
          <Input
            placeholder="Search community saves…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="h-8 pl-8 text-xs"
          />
        </div>
        <Select value={sort} onChange={(e) => setSort(e.target.value)} className="h-8 text-xs">
          <option value="new">Newest</option>
          <option value="top">Top voted</option>
        </Select>
        <Button size="sm" variant="outline" disabled={loading} onClick={() => void loadList()}>
          <RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
        </Button>
      </div>

      {error ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{error}</p> : null}

      <div className="grid gap-2">
        {items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-muted-foreground">
            {loading ? "Loading community saves…" : error ? "Community service unavailable right now." : "No community saves returned."}
          </p>
        ) : (
          items.map((item) => (
            <article
              key={item.id}
              className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <strong className="text-sm text-foreground">{item.title || item.id}</strong>
                  <p className="text-[11px] text-muted-foreground">
                    by {item.author || "Community"}
                    {item.completion != null ? ` · ${item.completion}%` : ""}
                    {item.cars != null ? ` · ${item.cars} cars` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  {item.doctorOk ? <Badge variant="good">Doctor OK</Badge> : null}
                  <Badge variant="outline">{item.votes ?? (item.up ?? 0) - (item.down ?? 0)} votes</Badge>
                </div>
              </div>
              {item.body ? <p className="text-muted-foreground">{item.body}</p> : null}
              <div className="flex flex-wrap items-center gap-1.5">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={async () => {
                    try {
                      const res = await apiJson<{ report: unknown }>("/api/sb/astraxo/community/preview", {
                        body: { id: item.id, sha256: item.sha256, size: item.size },
                      });
                      setPreview({ id: item.id, report: res.report });
                    } catch (reason) {
                      push(friendlyError(reason).text, "error");
                    }
                  }}
                >
                  Inspect
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!selectedSlot || !state?.selectionId}
                  onClick={async () => {
                    try {
                      await apiJson("/api/sb/astraxo/community/load", {
                        body: {
                          id: item.id,
                          sha256: item.sha256,
                          size: item.size,
                          targetSlot: selectedSlot,
                          selectionId: state?.selectionId,
                        },
                      });
                      push("Loaded community save into selected slot.", "success");
                    } catch (reason) {
                      push(friendlyError(reason).text, "error");
                    }
                  }}
                >
                  Load into slot
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={!signedIn}
                  aria-label="Upvote"
                  onClick={async () => {
                    await apiJson("/api/sb/astraxo/community/vote", { body: { id: item.id, vote: "up" } }).catch(() => null);
                    void loadList();
                  }}
                >
                  <ThumbsUp className="size-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={!signedIn}
                  aria-label="Downvote"
                  onClick={async () => {
                    await apiJson("/api/sb/astraxo/community/vote", { body: { id: item.id, vote: "down" } }).catch(() => null);
                    void loadList();
                  }}
                >
                  <ThumbsDown className="size-3.5" />
                </Button>
                <Button size="sm" variant="ghost" onClick={() => void openComments(item.id)}>
                  <MessageSquare className="size-3.5" /> Comments
                </Button>
              </div>
            </article>
          ))
        )}
      </div>

      <Dialog
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        title={createAcct ? "Create community account" : "Sign in to Community Saves"}
        footer={
          <>
            <Button variant="ghost" onClick={() => setAuthOpen(false)}>Cancel</Button>
            <Button variant="default" onClick={() => void handleAuth()}>{createAcct ? "Create account" : "Sign in"}</Button>
          </>
        }
      >
        <div className="grid gap-3 text-xs">
          <Input placeholder="Username" value={username} onChange={(e) => setUsername(e.target.value)} />
          <Input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <label className="flex items-center gap-2 text-muted-foreground">
            <input type="checkbox" checked={createAcct} onChange={(e) => setCreateAcct(e.target.checked)} />
            Create a new account
          </label>
        </div>
      </Dialog>

      <Dialog
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        title="Share selected save"
        footer={
          <>
            <Button variant="ghost" onClick={() => setShareOpen(false)}>Cancel</Button>
            <Button variant="default" disabled={!shareTitle.trim()} onClick={() => void handleShare()}>Publish</Button>
          </>
        }
      >
        <div className="grid gap-3 text-xs">
          <Input placeholder="Title" value={shareTitle} onChange={(e) => setShareTitle(e.target.value)} />
          <Textarea placeholder="Description" value={shareBody} onChange={(e) => setShareBody(e.target.value)} />
          <Input placeholder="Tags (comma separated)" value={shareTags} onChange={(e) => setShareTags(e.target.value)} />
        </div>
      </Dialog>

      <Dialog open={Boolean(preview)} onClose={() => setPreview(null)} title={`Inspect · ${preview?.id || ""}`}>
        <pre className="max-h-80 overflow-auto rounded bg-surface-2 p-3 text-[11px] text-muted-foreground">
          {JSON.stringify(preview?.report, null, 2)}
        </pre>
      </Dialog>

      <Dialog
        open={Boolean(activeComments)}
        onClose={() => setActiveComments(null)}
        title={`Comments · ${activeComments?.id || ""}`}
      >
        <div className="grid gap-3 text-xs">
          {(activeComments?.list || []).map((c, idx) => (
            <div key={`${c.n ?? idx}`} className="flex items-start justify-between gap-2 rounded border border-border bg-surface-2 p-2.5">
              <div>
                <strong className="text-foreground">{c.author || "User"}</strong>
                <p className="mt-0.5 text-muted-foreground">{c.body}</p>
              </div>
              {c.mine && c.n != null ? (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={async () => {
                    await apiJson("/api/sb/astraxo/community/comment-delete", {
                      body: { id: activeComments!.id, n: c.n },
                    }).catch(() => null);
                    await openComments(activeComments!.id);
                  }}
                >
                  <Trash2 className="size-3.5 text-danger" />
                </Button>
              ) : null}
            </div>
          ))}
          {signedIn && activeComments ? (
            <div className="flex gap-2">
              <Input
                placeholder="Write a comment…"
                value={activeComments.text}
                onChange={(e) => setActiveComments({ ...activeComments, text: e.target.value })}
              />
              <Button size="sm" onClick={() => void postComment()}>Post</Button>
            </div>
          ) : null}
        </div>
      </Dialog>
    </div>
  );
}
