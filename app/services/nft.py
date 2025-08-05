class Nft:

    def get_campaign(campaign: str) -> schemas.Campaign:
        pass 

    def gen_meta_file(user_id: str,
                      name: str, 
                      campaign_data: schemas.Campaign,
                      meta_dir: str
        ) -> str:
        content = f"""{{
        "name": "{name}",
        "symbol": "{campaign_data.nft_symbol}",
        "description": "{campaign_data.nft_description}",
        "image": "{campaign_data.nft_on_chain_image_url}",
        "attributes": [
            {{
                "trait_type": "Edition",
                "value": "{campaign_data.edition}"
            }}
        ]
        }}"""
        fname = sha256(f"{user_id}.{name}")
        try:
            if os.path.exists(settings.nft_meta_dir + fname):
                return campaign_data.nft_meta_url + fname
            with open(settings.nft_meta_dir + fname, "w", encoding="utf-8") as f:
                f.write(content)
            return campaign_data.nft_meta_url + fname
        except Exception as err:
            logger.error("gen nft meta failed: %s", err)
            return None