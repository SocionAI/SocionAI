import { browserSessionContract } from "../../../../tests/unit/browser-session-contract";
import { useCustomerSessionStore } from "@/store/session";

browserSessionContract({
  storageKey: "damco_customer_session",
  store: useCustomerSessionStore,
  platformAdmin: false,
});
