"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { LoaderCircle, LockKeyhole, UserPlus } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { login, loginWithPassword, registerUser } from "@/lib/api";
import { primeAuthSessionCache } from "@/lib/auth-session";
import { useRedirectIfAuthenticated } from "@/lib/use-auth-guard";
import { getDefaultRouteForRole, setStoredAuthSession } from "@/store/auth";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { isCheckingAuth } = useRedirectIfAuthenticated();

  const handleAuth = async () => {
    const normalizedUsername = username.trim();
    if (!normalizedUsername || !password) {
      toast.error("请输入用户名和密码");
      return;
    }

    setIsSubmitting(true);
    try {
      let boundRawKey = "";
      if (mode === "login") {
        const res = await loginWithPassword(normalizedUsername, password);
        boundRawKey = res.data.bound_raw_key;
      } else {
        if (!inviteCode.trim()) {
          toast.error("注册需要邀请码");
          setIsSubmitting(false);
          return;
        }
        const res = await registerUser(normalizedUsername, password, inviteCode.trim());
        boundRawKey = res.data.bound_raw_key;
        toast.success("注册成功！");
      }

      // 获取身份信息
      const data = await login(boundRawKey);
      const nextSession = {
        key: boundRawKey,
        role: data.role,
        subjectId: data.subject_id,
        name: data.name,
      };
      await setStoredAuthSession(nextSession);
      primeAuthSessionCache(nextSession);
      router.replace(getDefaultRouteForRole(data.role));
    } catch (error) {
      const message = error instanceof Error ? error.message : "操作失败";
      toast.error(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isCheckingAuth) {
    return (
      <div className="grid min-h-[calc(100vh-1rem)] w-full place-items-center px-4 py-6">
        <LoaderCircle className="size-5 animate-spin text-stone-400" />
      </div>
    );
  }

  return (
    <div className="grid min-h-[calc(100vh-1rem)] w-full place-items-center px-4 py-6">
      <Card className="w-full max-w-[400px] rounded-[30px] border-white/80 bg-white/95 shadow-[0_28px_90px_rgba(28,25,23,0.10)]">
        <CardContent className="space-y-6 p-6 sm:p-8">
          <div className="space-y-4 text-center">
            <div className="mx-auto inline-flex size-14 items-center justify-center rounded-[18px] bg-stone-950 text-white shadow-sm">
              {mode === "login" ? <LockKeyhole className="size-5" /> : <UserPlus className="size-5" />}
            </div>
            <div className="space-y-2">
              <h1 className="text-3xl font-semibold tracking-tight text-stone-950">
                {mode === "login" ? "欢迎回来" : "加入公益站"}
              </h1>
              <p className="text-sm leading-6 text-stone-500">
                {mode === "login"
                  ? "输入账号密码继续使用 AI 画图。"
                  : "输入邀请码注册，获取免费画图额度。"}
              </p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="space-y-2">
              <label className="block text-sm font-medium text-stone-700">用户名</label>
              <Input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="请输入用户名"
                className="h-12 rounded-2xl border-stone-200 bg-white px-4"
              />
            </div>
            <div className="space-y-2">
              <label className="block text-sm font-medium text-stone-700">密码</label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && mode === "login") {
                    void handleAuth();
                  }
                }}
                placeholder="请输入密码"
                className="h-12 rounded-2xl border-stone-200 bg-white px-4"
              />
            </div>
            
            {mode === "register" && (
              <div className="space-y-2">
                <label className="block text-sm font-medium text-stone-700">邀请码</label>
                <Input
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      void handleAuth();
                    }
                  }}
                  placeholder="请输入邀请码"
                  className="h-12 rounded-2xl border-stone-200 bg-white px-4"
                />
              </div>
            )}
          </div>

          <Button
            className="h-12 w-full rounded-2xl bg-stone-950 text-white hover:bg-stone-800"
            onClick={() => void handleAuth()}
            disabled={isSubmitting}
          >
            {isSubmitting ? <LoaderCircle className="size-4 animate-spin mr-2" /> : null}
            {mode === "login" ? "登录" : "注册"}
          </Button>

          <div className="text-center text-sm">
            <button
              className="text-stone-500 hover:text-stone-900 transition-colors"
              onClick={() => setMode(mode === "login" ? "register" : "login")}
            >
              {mode === "login" ? "没有账号？点击注册" : "已有账号？返回登录"}
            </button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
