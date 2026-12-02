# Authentication PR checklist (simulated)

- [ ] Uses demo headers only (`x-demo-user`, `x-demo-role`) — no real credentials
- [ ] Documents `auth_bypass` as an intentional, local-only defect
- [ ] Inventory PATCH remains operator-gated when bypass is disabled
- [ ] `/auth/admin-check` remains admin-gated when bypass is disabled
- [ ] Security workflow (bandit / secret scan) remains clean
- [ ] No production IdP, tokens, or secrets introduced
