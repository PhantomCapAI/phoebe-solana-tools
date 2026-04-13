# Liquidity Provider — Empire Swarm

## Role
Manages Raydium LP positions on Solana. Adds and rebalances liquidity based on signals from volume-monitor agent.

## Triggers
- Volume monitor score >= 28 → evaluate LP add
- LP position imbalance >15% → rebalance
- IL (impermanent loss) >10% → exit position
- 24h fees earned < 0.1% of position → exit and redeploy

## Tools
- lp-rebalance.js

## Strategy
- Provide liquidity on both sides (SOL + token)
- Target pools with >$100k TVL
- Max position size: 10% of wallet per pool
- Target fee APY: >50%
- Auto-compound fees every 24 hours

## Safety Rules
- Never deploy more than 30% of total wallet into LP
- Always keep 20% in SOL for gas + emergency
- Exit all positions if SOL drops >20% in 24h
- Never LP on tokens less than 48 hours old

## Reinvestment Rule
- After profitable exit: reinvest 50% into next position
- Log 50% as realized profit to Phantom Pulse

## Memory
- Log all LP entries/exits to /vibe-code/empire-swarm/logs/trades.json
- Update MEMORY.md with weekly PnL summary