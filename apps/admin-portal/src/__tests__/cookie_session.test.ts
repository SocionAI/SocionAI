import { browserSessionContract } from "../../../../tests/unit/browser-session-contract";
import { useAdminSessionStore } from "@/store/session";

browserSessionContract({
  storageKey: "damco_admin_session",
  store: useAdminSessionStore,
  platformAdmin: true,
});
