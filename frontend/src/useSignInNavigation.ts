import { useEffect, useRef } from "react";
import { useLocation, useNavigate } from "react-router";
import type { AccountSession } from "./accountSession";
import { currentSignInCapabilities, readSignInCapabilities, type SignInCapabilities } from "./accountCapabilities";

/** A deliberate click may cross /login once; history state cannot replay it. */
export function useSignInNavigation(account: AccountSession | null) {
  const location = useLocation();
  const navigate = useNavigate();
  const attempt = useRef<{ routeKey: string; cancelled: boolean } | null>(null);
  if (attempt.current && attempt.current.routeKey !== location.key) attempt.current.cancelled = true;
  const mounted = useRef(false);
  const requesting = useRef(false);
  const pending = useRef<{ epoch: number; observation: number; origin: string } | null>(null);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false; pending.current = null;
      if (attempt.current) attempt.current.cancelled = true;
    };
  }, []);

  function start(routeKey: string, keepDevice = false) {
    if (!account || requesting.current) return;
    const current = account.snapshot();
    if (current.status !== "anonymous" || current.busy) return;
    requesting.current = true;
    const navigation = { routeKey, cancelled: false };
    attempt.current = navigation;
    void account.startAuthorization("signIn", url => {
      // A late response must not take the reader away from another page.
      if (!mounted.current || navigation.cancelled) throw new Error("Sign-in route changed");
      window.location.assign(url);
    }, undefined, keepDevice).finally(() => { requesting.current = false; });
  }

  useEffect(() => {
    const intent = pending.current;
    if (!intent || !account) return;
    if (location.pathname !== "/login") {
      if (location.key !== intent.origin) pending.current = null;
      return;
    }
    let active = true;
    const onCapabilities = ({ deviceLogin }: SignInCapabilities) => {
      if (!active || pending.current !== intent) return;
      pending.current = null;
      const current = account.snapshot();
      if (!deviceLogin && current.epoch === intent.epoch && current.observation === intent.observation) start(location.key);
    };
    const known = currentSignInCapabilities(account.transport);
    if (known) onCapabilities(known);
    else void readSignInCapabilities(account.transport).then(onCapabilities);
    return () => { active = false; };
  }, [account, location.key, location.pathname]);

  return (keepDevice?: boolean) => {
    if (!account || !mounted.current || requesting.current || pending.current) return;
    const current = account.snapshot();
    if (current.status !== "anonymous" || current.busy) return;
    if (location.pathname === "/login") {
      const choice = document.getElementById("keep-device-sign-in");
      if (choice && keepDevice === undefined) choice.focus();
      else start(location.key, keepDevice === true);
      return;
    }
    pending.current = { epoch: current.epoch, observation: current.observation, origin: location.key };
    void navigate("/login");
  };
}
