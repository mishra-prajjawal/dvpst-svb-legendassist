.PHONY: verify verify-core verify-config verify-deploy
verify:
	bash scripts/verify.sh
verify-core:
	bash scripts/verify.sh --core
verify-config:
	bash scripts/verify.sh --config
verify-deploy:
	bash tests/deploy.sh
	bash tests/deploy-example.sh

.PHONY: verify-backend
verify-backend:
	bash scripts/verify-backend.sh

.PHONY: verify-client-contract
verify-client-contract:
	bash scripts/check-api-types.sh --check

.PHONY: verify-web verify-lighthouse
verify-web:
	VERIFY_WEB=1 bash scripts/verify-backend.sh

verify-lighthouse:
	bash scripts/verify-lighthouse.sh
