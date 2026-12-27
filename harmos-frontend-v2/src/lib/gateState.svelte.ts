export const gate = $state({
  phase: "bastion" as "clearance" | "bastion",
  unlocked: false,
  lockOpen: false,
  pendingClick: null as HTMLElement | null,
});
