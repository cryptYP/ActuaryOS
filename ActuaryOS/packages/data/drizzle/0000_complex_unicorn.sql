CREATE TYPE "public"."ai_run_status" AS ENUM('pending', 'running', 'completed', 'failed');--> statement-breakpoint
CREATE TYPE "public"."ai_run_type" AS ENUM('underwriting', 'reserve_memo', 'claims_memo', 'scenario');--> statement-breakpoint
CREATE TYPE "public"."claim_status" AS ENUM('pending', 'approved', 'declined', 'paid');--> statement-breakpoint
CREATE TYPE "public"."confidence_band" AS ENUM('low', 'medium', 'high');--> statement-breakpoint
CREATE TYPE "public"."coverage_type" AS ENUM('flight_delay', 'weather', 'shipping', 'event_cancellation', 'custom');--> statement-breakpoint
CREATE TYPE "public"."execution_status" AS ENUM('pending', 'executing', 'completed', 'failed');--> statement-breakpoint
CREATE TYPE "public"."payout_status" AS ENUM('created', 'submitted', 'confirmed', 'failed');--> statement-breakpoint
CREATE TYPE "public"."policy_status" AS ENUM('quoted', 'active', 'claimed', 'expired', 'cancelled');--> statement-breakpoint
CREATE TYPE "public"."pool_status" AS ENUM('draft', 'active', 'paused', 'closed');--> statement-breakpoint
CREATE TYPE "public"."quote_status" AS ENUM('pending', 'accepted', 'declined', 'expired');--> statement-breakpoint
CREATE TYPE "public"."recommendation" AS ENUM('approve', 'review', 'decline');--> statement-breakpoint
CREATE TYPE "public"."scenario_severity" AS ENUM('normal', 'moderate', 'severe', 'black_swan');--> statement-breakpoint
CREATE TYPE "public"."settlement_status" AS ENUM('pending', 'settled', 'failed');--> statement-breakpoint
CREATE TYPE "public"."trigger_outcome" AS ENUM('triggered', 'not_triggered', 'inconclusive');--> statement-breakpoint
CREATE TYPE "public"."user_role" AS ENUM('operator', 'provider', 'policyholder', 'analyst', 'admin');--> statement-breakpoint
CREATE TYPE "public"."wallet_provider" AS ENUM('xrpl_testnet', 'xrpl_mainnet', 'demo');--> statement-breakpoint
CREATE TABLE "ai_artifacts" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"ai_run_id" uuid NOT NULL,
	"type" varchar(128) NOT NULL,
	"content_markdown" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "ai_runs" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"type" "ai_run_type" NOT NULL,
	"status" "ai_run_status" DEFAULT 'pending' NOT NULL,
	"input_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"output_json" jsonb,
	"provider" varchar(128) NOT NULL,
	"model" varchar(128) NOT NULL,
	"tokens_used" integer,
	"duration_ms" integer,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "audit_logs" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"event_type" varchar(128) NOT NULL,
	"entity_type" varchar(128) NOT NULL,
	"entity_id" varchar(255) NOT NULL,
	"user_id" uuid,
	"payload_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"correlation_id" varchar(255) NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "capital_deposits" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"user_id" uuid NOT NULL,
	"amount" numeric(20, 2) NOT NULL,
	"currency" varchar(16) NOT NULL,
	"tx_hash" varchar(512),
	"status" varchar(32) DEFAULT 'pending' NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "chain_transactions" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"tx_hash" varchar(512) NOT NULL,
	"ledger_index" integer,
	"from_address" varchar(512) NOT NULL,
	"to_address" varchar(512) NOT NULL,
	"amount" numeric(20, 2) NOT NULL,
	"currency" varchar(16) NOT NULL,
	"issuer" varchar(512),
	"status" varchar(32) NOT NULL,
	"memo" text,
	"explorer_url" varchar(1024) NOT NULL,
	"timestamp" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "claims" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"policy_id" uuid NOT NULL,
	"trigger_event_id" uuid NOT NULL,
	"trigger_met" boolean NOT NULL,
	"trigger_reason" text NOT NULL,
	"payout_amount" numeric(20, 2) NOT NULL,
	"status" "claim_status" DEFAULT 'pending' NOT NULL,
	"memo_markdown" text,
	"ai_run_id" uuid,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "organizations" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"name" varchar(255) NOT NULL,
	"slug" varchar(255) NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "organizations_slug_unique" UNIQUE("slug")
);
--> statement-breakpoint
CREATE TABLE "payout_intents" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"claim_id" uuid NOT NULL,
	"policy_id" uuid NOT NULL,
	"to_address" varchar(512) NOT NULL,
	"amount" numeric(20, 2) NOT NULL,
	"currency" varchar(16) NOT NULL,
	"status" "payout_status" DEFAULT 'created' NOT NULL,
	"tx_hash" varchar(512),
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "policies" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"quote_id" uuid NOT NULL,
	"pool_id" uuid NOT NULL,
	"policyholder_id" uuid NOT NULL,
	"flight_number" varchar(32) NOT NULL,
	"airline" varchar(128) NOT NULL,
	"origin" varchar(16) NOT NULL,
	"destination" varchar(16) NOT NULL,
	"departure_date" varchar(32) NOT NULL,
	"trigger_threshold_minutes" integer NOT NULL,
	"payout_amount" numeric(20, 2) NOT NULL,
	"premium_paid" numeric(20, 2) NOT NULL,
	"status" "policy_status" DEFAULT 'quoted' NOT NULL,
	"premium_tx_hash" varchar(512),
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "policy_quotes" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"coverage_type" "coverage_type" NOT NULL,
	"flight_number" varchar(32) NOT NULL,
	"airline" varchar(128) NOT NULL,
	"origin" varchar(16) NOT NULL,
	"destination" varchar(16) NOT NULL,
	"departure_date" varchar(32) NOT NULL,
	"trigger_threshold_minutes" integer NOT NULL,
	"requested_payout" numeric(20, 2) NOT NULL,
	"probability_of_trigger" numeric(10, 6) NOT NULL,
	"expected_loss" numeric(20, 2) NOT NULL,
	"risk_load" numeric(20, 2) NOT NULL,
	"expense_load" numeric(20, 2) NOT NULL,
	"buffer_load" numeric(20, 2) NOT NULL,
	"premium" numeric(20, 2) NOT NULL,
	"recommendation" "recommendation" NOT NULL,
	"confidence_band" "confidence_band" NOT NULL,
	"reserve_impact_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"drivers_json" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"warnings_json" jsonb DEFAULT '[]'::jsonb NOT NULL,
	"memo_markdown" text DEFAULT '' NOT NULL,
	"status" "quote_status" DEFAULT 'pending' NOT NULL,
	"expires_at" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "policyholders" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"user_id" uuid,
	"wallet_address" varchar(512) NOT NULL,
	"name" varchar(255) NOT NULL,
	"email" varchar(255) NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "pools" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"org_id" uuid NOT NULL,
	"name" varchar(255) NOT NULL,
	"slug" varchar(255) NOT NULL,
	"coverage_type" "coverage_type" NOT NULL,
	"currency" varchar(16) DEFAULT 'RLUSD' NOT NULL,
	"reserve_target_ratio" numeric(10, 4) NOT NULL,
	"reserve_minimum" numeric(20, 2) NOT NULL,
	"max_exposure" numeric(20, 2) NOT NULL,
	"payout_rules_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"underwriting_config_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"status" "pool_status" DEFAULT 'draft' NOT NULL,
	"created_by_user_id" uuid NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "pools_slug_unique" UNIQUE("slug")
);
--> statement-breakpoint
CREATE TABLE "reserve_accounts" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"available_balance" numeric(20, 2) DEFAULT '0' NOT NULL,
	"locked_balance" numeric(20, 2) DEFAULT '0' NOT NULL,
	"total_deposited" numeric(20, 2) DEFAULT '0' NOT NULL,
	"total_withdrawn" numeric(20, 2) DEFAULT '0' NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "reserve_accounts_pool_id_unique" UNIQUE("pool_id")
);
--> statement-breakpoint
CREATE TABLE "reserve_executions" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"rebalance_intent_id" uuid NOT NULL,
	"executed_notional" numeric(20, 2) NOT NULL,
	"actual_cost" numeric(20, 2) NOT NULL,
	"actual_slippage" numeric(10, 6) NOT NULL,
	"status" "execution_status" DEFAULT 'pending' NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "reserve_rebalance_intents" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"action" varchar(32) NOT NULL,
	"quoted_notional" numeric(20, 2) NOT NULL,
	"estimated_cost" numeric(20, 2) NOT NULL,
	"estimated_slippage" numeric(10, 6) NOT NULL,
	"liquidity_warning" boolean DEFAULT false NOT NULL,
	"post_action_reserve_ratio" numeric(10, 4) NOT NULL,
	"post_action_solvency_buffer" numeric(10, 4) NOT NULL,
	"rationale" text NOT NULL,
	"status" "execution_status" DEFAULT 'pending' NOT NULL,
	"expires_at" timestamp with time zone,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "reserve_snapshots" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"available_balance" numeric(20, 2) NOT NULL,
	"locked_balance" numeric(20, 2) NOT NULL,
	"reserve_sufficiency" numeric(10, 4) NOT NULL,
	"timestamp" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "scenario_snapshots" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"severity" "scenario_severity" NOT NULL,
	"expected_loss" numeric(20, 2) NOT NULL,
	"stress_multiplier" numeric(10, 4) NOT NULL,
	"scenario_data_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "settlement_events" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"payout_intent_id" uuid NOT NULL,
	"tx_hash" varchar(512) NOT NULL,
	"ledger_index" integer,
	"status" "settlement_status" DEFAULT 'pending' NOT NULL,
	"settled_at" timestamp with time zone,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "solvency_snapshots" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"pool_id" uuid NOT NULL,
	"solvency_buffer" numeric(10, 4) NOT NULL,
	"stress_liabilities" numeric(20, 2) NOT NULL,
	"available_reserves" numeric(20, 2) NOT NULL,
	"timestamp" timestamp with time zone NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "trigger_events" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"flight_number" varchar(32) NOT NULL,
	"departure_date" varchar(32) NOT NULL,
	"actual_delay_minutes" integer NOT NULL,
	"outcome" "trigger_outcome" NOT NULL,
	"raw_data_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"source" varchar(64) DEFAULT 'simulation' NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "underwriting_decisions" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"quote_id" uuid NOT NULL,
	"recommendation" "recommendation" NOT NULL,
	"risk_features_json" jsonb DEFAULT '{}'::jsonb NOT NULL,
	"memo_markdown" text DEFAULT '' NOT NULL,
	"ai_run_id" uuid,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "users" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"email" varchar(255) NOT NULL,
	"name" varchar(255) NOT NULL,
	"role" "user_role" NOT NULL,
	"org_id" uuid NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "users_email_unique" UNIQUE("email")
);
--> statement-breakpoint
CREATE TABLE "wallet_connections" (
	"id" uuid PRIMARY KEY DEFAULT gen_random_uuid() NOT NULL,
	"user_id" uuid NOT NULL,
	"address" varchar(512) NOT NULL,
	"provider_type" "wallet_provider" NOT NULL,
	"network" varchar(64) NOT NULL,
	"is_active" boolean DEFAULT true NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
ALTER TABLE "ai_artifacts" ADD CONSTRAINT "ai_artifacts_ai_run_id_ai_runs_id_fk" FOREIGN KEY ("ai_run_id") REFERENCES "public"."ai_runs"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "audit_logs" ADD CONSTRAINT "audit_logs_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "capital_deposits" ADD CONSTRAINT "capital_deposits_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "capital_deposits" ADD CONSTRAINT "capital_deposits_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "claims" ADD CONSTRAINT "claims_policy_id_policies_id_fk" FOREIGN KEY ("policy_id") REFERENCES "public"."policies"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "claims" ADD CONSTRAINT "claims_trigger_event_id_trigger_events_id_fk" FOREIGN KEY ("trigger_event_id") REFERENCES "public"."trigger_events"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "claims" ADD CONSTRAINT "claims_ai_run_id_ai_runs_id_fk" FOREIGN KEY ("ai_run_id") REFERENCES "public"."ai_runs"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "payout_intents" ADD CONSTRAINT "payout_intents_claim_id_claims_id_fk" FOREIGN KEY ("claim_id") REFERENCES "public"."claims"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "payout_intents" ADD CONSTRAINT "payout_intents_policy_id_policies_id_fk" FOREIGN KEY ("policy_id") REFERENCES "public"."policies"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "policies" ADD CONSTRAINT "policies_quote_id_policy_quotes_id_fk" FOREIGN KEY ("quote_id") REFERENCES "public"."policy_quotes"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "policies" ADD CONSTRAINT "policies_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "policies" ADD CONSTRAINT "policies_policyholder_id_policyholders_id_fk" FOREIGN KEY ("policyholder_id") REFERENCES "public"."policyholders"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "policy_quotes" ADD CONSTRAINT "policy_quotes_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "policyholders" ADD CONSTRAINT "policyholders_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "pools" ADD CONSTRAINT "pools_org_id_organizations_id_fk" FOREIGN KEY ("org_id") REFERENCES "public"."organizations"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "pools" ADD CONSTRAINT "pools_created_by_user_id_users_id_fk" FOREIGN KEY ("created_by_user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "reserve_accounts" ADD CONSTRAINT "reserve_accounts_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "reserve_executions" ADD CONSTRAINT "reserve_executions_rebalance_intent_id_reserve_rebalance_intents_id_fk" FOREIGN KEY ("rebalance_intent_id") REFERENCES "public"."reserve_rebalance_intents"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "reserve_rebalance_intents" ADD CONSTRAINT "reserve_rebalance_intents_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "reserve_snapshots" ADD CONSTRAINT "reserve_snapshots_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "scenario_snapshots" ADD CONSTRAINT "scenario_snapshots_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "settlement_events" ADD CONSTRAINT "settlement_events_payout_intent_id_payout_intents_id_fk" FOREIGN KEY ("payout_intent_id") REFERENCES "public"."payout_intents"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "solvency_snapshots" ADD CONSTRAINT "solvency_snapshots_pool_id_pools_id_fk" FOREIGN KEY ("pool_id") REFERENCES "public"."pools"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "underwriting_decisions" ADD CONSTRAINT "underwriting_decisions_quote_id_policy_quotes_id_fk" FOREIGN KEY ("quote_id") REFERENCES "public"."policy_quotes"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "underwriting_decisions" ADD CONSTRAINT "underwriting_decisions_ai_run_id_ai_runs_id_fk" FOREIGN KEY ("ai_run_id") REFERENCES "public"."ai_runs"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "users" ADD CONSTRAINT "users_org_id_organizations_id_fk" FOREIGN KEY ("org_id") REFERENCES "public"."organizations"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "wallet_connections" ADD CONSTRAINT "wallet_connections_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "audit_logs_event_type_idx" ON "audit_logs" USING btree ("event_type");--> statement-breakpoint
CREATE INDEX "audit_logs_entity_idx" ON "audit_logs" USING btree ("entity_type","entity_id");--> statement-breakpoint
CREATE INDEX "audit_logs_correlation_idx" ON "audit_logs" USING btree ("correlation_id");--> statement-breakpoint
CREATE INDEX "audit_logs_created_at_idx" ON "audit_logs" USING btree ("created_at");--> statement-breakpoint
CREATE INDEX "chain_transactions_tx_hash_idx" ON "chain_transactions" USING btree ("tx_hash");--> statement-breakpoint
CREATE INDEX "claims_policy_idx" ON "claims" USING btree ("policy_id");--> statement-breakpoint
CREATE INDEX "claims_status_idx" ON "claims" USING btree ("status");--> statement-breakpoint
CREATE INDEX "policies_pool_status_idx" ON "policies" USING btree ("pool_id","status");--> statement-breakpoint
CREATE INDEX "policies_flight_date_idx" ON "policies" USING btree ("flight_number","departure_date");--> statement-breakpoint
CREATE INDEX "policy_quotes_pool_status_idx" ON "policy_quotes" USING btree ("pool_id","status");--> statement-breakpoint
CREATE INDEX "pools_org_status_idx" ON "pools" USING btree ("org_id","status");--> statement-breakpoint
CREATE INDEX "trigger_events_flight_date_idx" ON "trigger_events" USING btree ("flight_number","departure_date");