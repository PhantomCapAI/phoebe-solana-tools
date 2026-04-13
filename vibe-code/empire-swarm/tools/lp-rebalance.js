const { Connection, PublicKey, Keypair } = require('@solana/web3.js');
const { Token, TOKEN_PROGRAM_ID } = require('@solana/spl-token');
const axios = require('axios');
const fs = require('fs');

const RPC_URL = process.env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
const JUPITER_API = 'https://quote-api.jup.ag/v6';
const connection = new Connection(RPC_URL, 'confirmed');

async function getWalletBalance(walletAddress) {
  const pubkey = new PublicKey(walletAddress);
  const balance = await connection.getBalance(pubkey);
  return balance / 1e9; // Convert lamports to SOL
}

async function getJupiterQuote(inputMint, outputMint, amount) {
  const response = await axios.get(`${JUPITER_API}/quote`, {
    params: {
      inputMint,
      outputMint,
      amount: Math.floor(amount * 1e9),
      slippageBps: 50
    }
  });
  return response.data;
}

async function executeSwap(quoteResponse, walletKeypair) {
  const { data: swapTransaction } = await axios.post(`${JUPITER_API}/swap`, {
    quoteResponse,
    userPublicKey: walletKeypair.publicKey.toString(),
    wrapAndUnwrapSol: true,
    dynamicComputeUnitLimit: true,
    prioritizationFeeLamports: 'auto'
  });

  const swapTransactionBuf = Buffer.from(swapTransaction.swapTransaction, 'base64');
  console.log(`[LP] Swap transaction prepared: ${swapTransactionBuf.length} bytes`);
  return swapTransaction;
}

async function checkLPPosition(poolAddress) {
  try {
    const response = await axios.get(
      `https://api.raydium.io/v2/ammV3/ammPools`,
      { params: { ids: poolAddress } }
    );
    const pool = response.data.data?.[0];
    if (!pool) return null;

    return {
      poolAddress,
      tvl: pool.tvl,
      volume24h: pool.volume24h,
      feeApy: pool.feeApy,
      price: pool.price,
      tokenA: pool.mintA,
      tokenB: pool.mintB
    };
  } catch (e) {
    console.log(`[LP] Error checking pool ${poolAddress}:`, e.message);
    return null;
  }
}

async function evaluateAndRebalance(walletAddress, positions) {
  const balance = await getWalletBalance(walletAddress);
  console.log(`[LP] Wallet balance: ${balance} SOL`);

  const results = [];

  for (const position of positions) {
    const poolData = await checkLPPosition(position.poolAddress);
    if (!poolData) continue;

    const action = {
      poolAddress: position.poolAddress,
      currentValue: position.value,
      feeApy: poolData.feeApy,
      tvl: poolData.tvl,
      recommendation: null
    };

    if (poolData.feeApy < 50) {
      action.recommendation = 'EXIT — low fee APY';
    } else if (poolData.tvl < 100000) {
      action.recommendation = 'EXIT — low TVL';
    } else if (position.il > 10) {
      action.recommendation = 'EXIT — high impermanent loss';
    } else {
      action.recommendation = 'HOLD — position healthy';
    }

    results.push(action);
    console.log(`[LP] Pool ${position.poolAddress}: ${action.recommendation}`);
    await new Promise(r => setTimeout(r, 500));
  }

  const logPath = '/tmp/lp-rebalance-log.json';
  fs.writeFileSync(logPath, JSON.stringify({ timestamp: new Date().toISOString(), balance, results }, null, 2));
  return results;
}

async function addLiquidity(poolAddress, solAmount, walletAddress) {
  console.log(`[LP] Evaluating liquidity add to ${poolAddress} with ${solAmount} SOL`);

  const poolData = await checkLPPosition(poolAddress);
  if (!poolData) return { success: false, reason: 'Pool not found' };

  if (poolData.tvl < 100000) return { success: false, reason: 'TVL too low' };
  if (poolData.feeApy < 50) return { success: false, reason: 'Fee APY too low' };

  const balance = await getWalletBalance(walletAddress);
  const maxDeploy = balance * 0.1;

  if (solAmount > maxDeploy) {
    solAmount = maxDeploy;
    console.log(`[LP] Capped position to ${solAmount} SOL (10% of wallet)`);
  }

  console.log(`[LP] Ready to add ${solAmount} SOL to pool ${poolAddress}`);
  return {
    success: true,
    poolAddress,
    solAmount,
    poolData,
    status: 'READY — add wallet keypair to execute'
  };
}

module.exports = { getWalletBalance, getJupiterQuote, checkLPPosition, evaluateAndRebalance, addLiquidity };