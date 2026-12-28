# The Random Forest

2,500 Spores that learn to smell a rug pull. Powers sporesociety.xyz/sniff.html.

Every hour, GitHub runs `scripts/run.js` for free. It:

1. finds fresh Solana coins and records every Spore's vote before anyone knows the outcome
2. checks coins from a day earlier. A collapse means down 80% or more, or liquidity gone
3. retrains all 2,500 trees once enough new results are in. The new forest only goes live if it does at least as well as the current one on recent coins that neither has studied

Results are saved on the `data` branch. The website reads them from there.

To turn it on: make a **public** repository named `spore-forest`, upload these files (including the `.github` folder), and open the Actions tab to check that "The forest learns" is running. Then put `yourname/spore-forest` in the website's `sniff-config.js`.
