"use client";

import { useEffect, useMemo, useState } from "react";
import {
  LoaderCircle,
  Plus,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  createAdminInvites,
  deleteAdminInvite,
  fetchAdminInvites,
  type AccountTier,
  type InviteCode,
} from "@/lib/api";

let cachedItems: InviteCode[] | null = null;

function AccountTierSelect({
  value,
  onChange,
}: {
  value: AccountTier;
  onChange: (val: AccountTier) => void;
}) {
  return (
    <div className="space-y-2">
      <label className="text-xs font-semibold tracking-wide text-stone-500 uppercase">
        账号身份 (Tier)
      </label>
      <Select value={value} onValueChange={onChange as any}>
        <SelectTrigger className="h-12 w-full rounded-2xl border-stone-200 bg-white shadow-none">
          <SelectValue placeholder="选择身份" />
        </SelectTrigger>
        <SelectContent className="rounded-xl border-stone-200 shadow-xl">
          <SelectItem value="free">
            <div className="flex items-center gap-2">
              <span className="font-medium text-stone-700">Free</span>
              <span className="text-xs text-stone-400">默认权限</span>
            </div>
          </SelectItem>
          <SelectItem value="premium">
            <div className="flex items-center gap-2">
              <span className="font-medium text-purple-600">Premium</span>
              <span className="text-xs text-stone-400">高级权限</span>
            </div>
          </SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}

export function InvitesCard() {
  const [items, setItems] = useState<InviteCode[]>(cachedItems || []);
  const [isLoading, setIsLoading] = useState(!cachedItems);
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState("20");

  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [isCreating, setIsCreating] = useState(false);

  // Form State
  const [count, setCount] = useState(1);
  const [maxUses, setMaxUses] = useState(1);
  const [accountTier, setAccountTier] = useState<AccountTier>("free");
  
  const [imageDailyQuota, setImageDailyQuota] = useState("");
  const [imageDailyUnlimited, setImageDailyUnlimited] = useState(false);
  const [imageMonthlyQuota, setImageMonthlyQuota] = useState("");
  const [imageMonthlyUnlimited, setImageMonthlyUnlimited] = useState(true);
  const [imageTotalQuota, setImageTotalQuota] = useState("100");
  const [imageTotalUnlimited, setImageTotalUnlimited] = useState(false);

  const [chatDailyQuota, setChatDailyQuota] = useState("");
  const [chatDailyUnlimited, setChatDailyUnlimited] = useState(false);
  const [chatMonthlyQuota, setChatMonthlyQuota] = useState("");
  const [chatMonthlyUnlimited, setChatMonthlyUnlimited] = useState(true);
  const [chatTotalQuota, setChatTotalQuota] = useState("");
  const [chatTotalUnlimited, setChatTotalUnlimited] = useState(true);

  const [deletingItem, setDeletingItem] = useState<InviteCode | null>(null);
  const [pendingIds, setPendingIds] = useState<Set<string>>(new Set());

  const loadData = async (force = false) => {
    if (force) setIsLoading(true);
    try {
      const res = await fetchAdminInvites();
      setItems(res.data);
      cachedItems = res.data;
    } catch (error) {
      toast.error("获取邀请码失败");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300);
    return () => clearTimeout(timer);
  }, [query]);

  const filteredItems = useMemo(() => {
    if (!debouncedQuery) return items;
    const q = debouncedQuery.toLowerCase();
    return items.filter((item) => item.code.toLowerCase().includes(q));
  }, [items, debouncedQuery]);

  const pageCount = Math.max(1, Math.ceil(filteredItems.length / Number(pageSize)));
  const safePage = Math.min(page, pageCount);
  const startIndex = (safePage - 1) * Number(pageSize);
  const currentRows = filteredItems.slice(startIndex, startIndex + Number(pageSize));

  const handleCreate = async () => {
    if (count < 1) {
      toast.error("数量必须大于0");
      return;
    }
    
    setIsCreating(true);
    try {
      const payload = {
        count: Math.max(1, count),
        max_uses: Math.max(1, maxUses),
        account_tier: accountTier,
        image_daily_quota: parseInt(imageDailyQuota) || 0,
        image_daily_unlimited: imageDailyUnlimited,
        image_monthly_quota: parseInt(imageMonthlyQuota) || 0,
        image_monthly_unlimited: imageMonthlyUnlimited,
        image_total_quota: parseInt(imageTotalQuota) || 0,
        image_total_unlimited: imageTotalUnlimited,
        chat_daily_quota: parseInt(chatDailyQuota) || 0,
        chat_daily_unlimited: chatDailyUnlimited,
        chat_monthly_quota: parseInt(chatMonthlyQuota) || 0,
        chat_monthly_unlimited: chatMonthlyUnlimited,
        chat_total_quota: parseInt(chatTotalQuota) || 0,
        chat_total_unlimited: chatTotalUnlimited,
      };

      const res = await createAdminInvites(payload);
      toast.success(`成功生成 ${res.data.length} 个邀请码`);
      setItems((prev) => {
        const next = [...res.data, ...prev];
        cachedItems = next;
        return next;
      });
      setCreateDialogOpen(false);
    } catch (error) {
      const message = error instanceof Error ? error.message : "创建失败";
      toast.error(message);
    } finally {
      setIsCreating(false);
    }
  };

  const handleDelete = async () => {
    if (!deletingItem) return;
    setPendingIds((prev) => new Set(prev).add(deletingItem.id));
    try {
      await deleteAdminInvite(deletingItem.id);
      toast.success("已删除邀请码");
      setItems((prev) => {
        const next = prev.filter((i) => i.id !== deletingItem.id);
        cachedItems = next;
        return next;
      });
      setDeletingItem(null);
    } catch (error) {
      toast.error("删除失败");
    } finally {
      setPendingIds((prev) => {
        const next = new Set(prev);
        next.delete(deletingItem.id);
        return next;
      });
    }
  };

  if (isLoading && items.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center">
        <LoaderCircle className="size-6 animate-spin text-stone-300" />
      </div>
    );
  }

  const renderQuotaInput = (
    label: string,
    quota: string,
    setQuota: (q: string) => void,
    unlimited: boolean,
    setUnlimited: (u: boolean) => void
  ) => (
    <div className="space-y-2 rounded-2xl border border-stone-200 bg-white p-4">
      <div className="flex items-center justify-between">
        <label className="text-xs font-semibold text-stone-700">{label}</label>
        <div className="flex items-center gap-2">
          <Checkbox
            checked={unlimited}
            onCheckedChange={(c) => setUnlimited(Boolean(c))}
          />
          <label className="text-xs text-stone-500">不限</label>
        </div>
      </div>
      {!unlimited && (
        <Input
          type="number"
          placeholder="额度"
          value={quota}
          onChange={(e) => setQuota(e.target.value)}
          className="h-10 rounded-xl"
        />
      )}
    </div>
  );

  return (
    <>
      <Card className="overflow-hidden rounded-[24px] border-stone-200/60 bg-white/50 shadow-sm backdrop-blur-xl">
        <div className="border-b border-stone-100 bg-white/50 px-5 py-4">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-1 items-center gap-3">
              <div className="relative max-w-sm flex-1">
                <Search className="absolute top-1/2 left-3 -translate-y-1/2 size-4 text-stone-400" />
                <Input
                  placeholder="搜索邀请码..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="h-10 w-full rounded-full border-stone-200 bg-white pl-9 shadow-sm transition-colors hover:border-stone-300 focus-visible:border-stone-400 focus-visible:ring-0"
                />
              </div>
              <Button
                variant="outline"
                size="icon"
                className="size-10 shrink-0 rounded-full border-stone-200 bg-white shadow-sm"
                onClick={() => void loadData(true)}
              >
                <RefreshCw className="size-4 text-stone-600" />
              </Button>
            </div>
            <Button
              className="h-10 shrink-0 rounded-full bg-stone-900 px-5 text-white shadow-sm hover:bg-stone-800"
              onClick={() => {
                setCount(1);
                setMaxUses(1);
                setAccountTier("free");
                setImageDailyQuota("");
                setImageDailyUnlimited(false);
                setImageMonthlyQuota("");
                setImageMonthlyUnlimited(true);
                setImageTotalQuota("100");
                setImageTotalUnlimited(false);
                setChatDailyQuota("");
                setChatDailyUnlimited(false);
                setChatMonthlyQuota("");
                setChatMonthlyUnlimited(true);
                setChatTotalQuota("");
                setChatTotalUnlimited(true);
                setCreateDialogOpen(true);
              }}
            >
              <Plus className="mr-1.5 size-4" />
              批量生成邀请码
            </Button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-stone-50/80 text-xs uppercase tracking-wider text-stone-500">
              <tr>
                <th className="px-4 py-3 font-medium">邀请码</th>
                <th className="px-4 py-3 font-medium">使用次数</th>
                <th className="px-4 py-3 font-medium">包含额度</th>
                <th className="px-4 py-3 font-medium">身份</th>
                <th className="w-[100px] px-4 py-3 font-medium text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 bg-white">
              {currentRows.map((item) => (
                <tr key={item.id} className="hover:bg-stone-50/50 transition-colors">
                  <td className="px-4 py-3">
                    <span className="font-mono font-medium text-stone-800">{item.code}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="text-stone-600 font-data">
                      {item.used_count} / {item.max_uses}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-stone-600 text-xs">
                    画图: 日 {item.image_daily_unlimited ? '不限' : item.image_daily_quota} / 月 {item.image_monthly_unlimited ? '不限' : item.image_monthly_quota} / 总 {item.image_total_unlimited ? '不限' : item.image_total_quota} <br/>
                    对话: 日 {item.chat_daily_unlimited ? '不限' : item.chat_daily_quota} / 月 {item.chat_monthly_unlimited ? '不限' : item.chat_monthly_quota} / 总 {item.chat_total_unlimited ? '不限' : item.chat_total_quota}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant="secondary" className="font-mono text-[10px] uppercase">
                      {item.account_tier}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-8 text-stone-400 hover:text-rose-600 hover:bg-rose-50"
                      onClick={() => setDeletingItem(item)}
                    >
                      <Trash2 className="size-4" />
                    </Button>
                  </td>
                </tr>
              ))}
              {currentRows.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-stone-400">
                    暂无邀请码
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Dialog open={createDialogOpen} onOpenChange={setCreateDialogOpen}>
        <DialogContent className="max-w-4xl overflow-hidden rounded-[32px] border-white/80 bg-stone-50/95 p-0 shadow-2xl backdrop-blur-2xl">
          <DialogHeader className="bg-white/50 px-8 pt-8 pb-6 backdrop-blur-md">
            <DialogTitle className="text-2xl font-semibold text-stone-900">
              生成邀请码
            </DialogTitle>
          </DialogHeader>

          <div className="max-h-[60vh] overflow-y-auto px-8 py-6">
            <div className="space-y-8">
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <label className="text-xs font-semibold uppercase text-stone-500">
                      生成数量
                    </label>
                    <Input
                      type="number"
                      value={count}
                      onChange={(e) => setCount(parseInt(e.target.value) || 1)}
                      className="h-12 rounded-2xl bg-white"
                    />
                  </div>
                  <AccountTierSelect value={accountTier} onChange={setAccountTier} />
                </div>
                <div className="space-y-2">
                  <label className="text-xs font-semibold uppercase text-stone-500">
                    每个码可用次数
                  </label>
                  <Input
                    type="number"
                    value={maxUses}
                    onChange={(e) => setMaxUses(parseInt(e.target.value) || 1)}
                    className="h-12 rounded-2xl bg-white"
                  />
                </div>
              </div>

              <div className="space-y-4">
                <h3 className="text-sm font-medium text-stone-900">新用户预设额度 - 画图</h3>
                <div className="grid gap-4 sm:grid-cols-3">
                  {renderQuotaInput("画图日限额", imageDailyQuota, setImageDailyQuota, imageDailyUnlimited, setImageDailyUnlimited)}
                  {renderQuotaInput("画图月限额", imageMonthlyQuota, setImageMonthlyQuota, imageMonthlyUnlimited, setImageMonthlyUnlimited)}
                  {renderQuotaInput("画图总额度", imageTotalQuota, setImageTotalQuota, imageTotalUnlimited, setImageTotalUnlimited)}
                </div>
              </div>

              <div className="space-y-4">
                <h3 className="text-sm font-medium text-stone-900">新用户预设额度 - 对话</h3>
                <div className="grid gap-4 sm:grid-cols-3">
                  {renderQuotaInput("对话日限额", chatDailyQuota, setChatDailyQuota, chatDailyUnlimited, setChatDailyUnlimited)}
                  {renderQuotaInput("对话月限额", chatMonthlyQuota, setChatMonthlyQuota, chatMonthlyUnlimited, setChatMonthlyUnlimited)}
                  {renderQuotaInput("对话总额度", chatTotalQuota, setChatTotalQuota, chatTotalUnlimited, setChatTotalUnlimited)}
                </div>
              </div>

            </div>
          </div>

          <DialogFooter className="bg-white/50 px-8 py-5 backdrop-blur-md">
            <Button
              variant="outline"
              onClick={() => setCreateDialogOpen(false)}
              className="h-12 rounded-2xl px-6"
            >
              取消
            </Button>
            <Button
              onClick={() => void handleCreate()}
              disabled={isCreating}
              className="h-12 rounded-2xl bg-stone-900 px-8 text-white hover:bg-stone-800"
            >
              {isCreating && <LoaderCircle className="mr-2 size-4 animate-spin" />}
              生成
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={Boolean(deletingItem)} onOpenChange={(open) => (!open ? setDeletingItem(null) : null)}>
        <DialogContent className="max-w-md overflow-hidden rounded-[28px] p-0">
          <div className="flex flex-col items-center p-8 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-rose-100 text-rose-600">
              <Trash2 className="size-6" />
            </div>
            <DialogTitle className="mb-2 text-xl font-semibold">确认删除邀请码？</DialogTitle>
            <p className="text-sm text-stone-500">删除后使用该邀请码注册将失效。</p>
          </div>
          <DialogFooter className="bg-stone-50/80 px-6 py-4">
            <Button variant="ghost" onClick={() => setDeletingItem(null)}>取消</Button>
            <Button
              className="bg-rose-600 text-white hover:bg-rose-700"
              onClick={() => void handleDelete()}
              disabled={deletingItem ? pendingIds.has(deletingItem.id) : false}
            >
              删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
