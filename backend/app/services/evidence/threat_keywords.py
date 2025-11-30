THREAT_KEYWORDS = {
    # ------------------------------------------
    # 🔥 CRITICAL: Direct criminal activity
    # ------------------------------------------
    "CRITICAL": [
        # Weapons & Terror
        "ak47", "ak-47", "ak 47",
        "smuggle weapons", "weapon shipment", "gun deal",
        "illegal arms", "arms trafficking", "arms dealer",
        "bomb", "explosive", "detonator", "rpg", "grenade",
        "sniper rifle", "suicide attack", "terror funding",
        "kill order", "hitman",

        # Drugs
        "drug shipment", "cocaine", "heroin", "meth", "mdma",
        "darknet drugs", "drug smuggling", "cartel payment",
        "drug mule", "sell drugs", "pure coke", "weed bulk",

        # Crypto Crime
        "mixing service", "tumbler", "cryptomixer",
        "money laundering", "wash trade",
        "darknet market", "silk road",
        "stolen crypto", "fraud wallet",
        "ransom payment", "crypto ransom",
        "blackmail crypto",
    ],

    # ------------------------------------------
    # 🔥 HIGH: Strong indicators of illegal activity
    # ------------------------------------------
    "HIGH": [
        # Weapons
        "pistol", "revolver", "handgun", "ammo", "magazine",
        "gun parts", "rifle", "weapon parts",
        "illegal gun", "unregistered gun",

        # Drugs
        "sell weed", "bulk weed", "420 supply",
        "drug price", "per gram rate", "drug deal",
        "amphetamine", "chemical supply",

        # Crypto
        "private key", "seed phrase", "24 words", "secret phrase",
        "send btc", "send usdt", "btc address", "eth address",
        "withdraw crypto", "crypto mule", "fake exchange",
        "profit scheme", "binance id",
    ],

    # ------------------------------------------
    # 🟠 MEDIUM: Suspicious but not directly illegal
    # ------------------------------------------
    "MEDIUM": [
        # Weapons
        "knife sale", "tactical gear", "scope", "silencer",
        "weapon cleaning kits",

        # Drugs
        "edibles", "hash", "brownies", "weed strain",
        "chemical formula", "powder",

        # Crypto
        "pump and dump", "airdrop scam", "giveaway scam",
        "unverified token", "metamask issue",
        "swap tokens", "liquidity pool",
        "mining contract",
    ],

    # ------------------------------------------
    # 🟢 LOW: General domain references
    # ------------------------------------------
    "LOW": [
        # Weapons
        "gun", "ammo", "weapon", "knife",

        # Drugs
        "weed", "marijuana", "cannabis",

        # Crypto
        "wallet", "crypto", "bitcoin", "ethereum",
        "binance", "token", "tx id", "transaction hash",
        "blockchain",
    ],
}
