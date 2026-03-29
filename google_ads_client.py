"""
google_ads_client.py — thin wrapper around the Google Ads API.

Handles:
  - Creating responsive search ads on an existing campaign
  - Fetching CPA for a specific ad after the measurement window
  - Pausing a discarded ad

Requires:
  - google-ads Python SDK  (pip install google-ads)
  - google-ads.yaml credentials file (OAuth2 or service account)
  - GOOGLE_ADS_CUSTOMER_ID and GOOGLE_ADS_CAMPAIGN_ID in .env
"""

from google.ads.googleads.client import GoogleAdsClient as _GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
from datetime import date, timedelta


class GoogleAdsClient:
    def __init__(self, customer_id: str, campaign_id: str, credentials_path: str):
        self.customer_id      = customer_id.replace("-", "")
        self.campaign_id      = campaign_id
        self.credentials_path = credentials_path
        self._client          = _GoogleAdsClient.load_from_storage(credentials_path)

    # ------------------------------------------------------------------ #
    #  Create a new Responsive Search Ad in the campaign                  #
    # ------------------------------------------------------------------ #
    def create_ad(self, experiment: dict) -> str:
        """
        Creates an ad group + responsive search ad.
        Returns the ad resource name (used as ad_id in logs).
        """
        client = self._client
        ad_group_service    = client.get_service("AdGroupService")
        ad_group_ad_service = client.get_service("AdGroupAdService")

        # --- Create ad group ---
        ad_group_op = client.get_type("AdGroupOperation")
        ag = ad_group_op.create
        ag.name   = f"agent-exp-{experiment['variable']}-{date.today().isoformat()}"
        ag.status = client.enums.AdGroupStatusEnum.ENABLED
        ag.campaign = f"customers/{self.customer_id}/campaigns/{self.campaign_id}"
        ag.type_    = client.enums.AdGroupTypeEnum.SEARCH_STANDARD

        ag_response = ad_group_service.mutate_ad_groups(
            customer_id=self.customer_id, operations=[ad_group_op]
        )
        ad_group_resource = ag_response.results[0].resource_name

        # --- Create responsive search ad ---
        ad_group_ad_op = client.get_type("AdGroupAdOperation")
        ada = ad_group_ad_op.create
        ada.ad_group = ad_group_resource
        ada.status   = client.enums.AdGroupAdStatusEnum.ENABLED

        rsa = ada.ad.responsive_search_ad

        # Headlines (Google requires 3–15; we pin 3 from the approved bank)
        for text in [experiment["headline"], experiment["cta"], "Expert weight management online"]:
            headline = client.get_type("AdTextAsset")
            headline.text = text
            rsa.headlines.append(headline)

        # Descriptions (Google requires 2–4)
        for text in [experiment["body"], "All plans reviewed by our clinical team."]:
            desc = client.get_type("AdTextAsset")
            desc.text = text
            rsa.descriptions.append(desc)

        ada.ad.final_urls.append("https://your-pharmacy.co.uk/weight-management")

        ada_response = ad_group_ad_service.mutate_ad_group_ads(
            customer_id=self.customer_id, operations=[ad_group_ad_op]
        )
        ad_resource = ada_response.results[0].resource_name
        return ad_resource

    # ------------------------------------------------------------------ #
    #  Fetch CPA for an ad over the last 24h                              #
    # ------------------------------------------------------------------ #
    def get_cpa(self, ad_id: str) -> float:
        """
        Returns CPA (cost / conversions) for the given ad resource name.
        Looks back over the last 2 days to capture same-day conversions.
        """
        client       = self._client
        ga_service   = client.get_service("GoogleAdsService")
        yesterday    = (date.today() - timedelta(days=1)).isoformat()
        today        = date.today().isoformat()

        query = f"""
            SELECT
                ad_group_ad.resource_name,
                metrics.cost_micros,
                metrics.conversions
            FROM ad_group_ad
            WHERE ad_group_ad.resource_name = '{ad_id}'
              AND segments.date BETWEEN '{yesterday}' AND '{today}'
        """

        response = ga_service.search(customer_id=self.customer_id, query=query)
        total_cost        = 0
        total_conversions = 0

        for row in response:
            total_cost        += row.metrics.cost_micros / 1_000_000
            total_conversions += row.metrics.conversions

        if total_conversions == 0:
            return float("inf")  # No conversions = worst possible CPA

        return total_cost / total_conversions

    # ------------------------------------------------------------------ #
    #  Pause a discarded ad                                               #
    # ------------------------------------------------------------------ #
    def pause_ad(self, ad_id: str):
        """Pauses an ad that failed to beat the baseline."""
        client              = self._client
        ad_group_ad_service = client.get_service("AdGroupAdService")

        op            = client.get_type("AdGroupAdOperation")
        op.update.resource_name = ad_id
        op.update.status        = client.enums.AdGroupAdStatusEnum.PAUSED

        client.copy_from(
            op.update_mask,
            client.get_type("FieldMask", version="v18"),
        )
        op.update_mask.paths.append("status")

        ad_group_ad_service.mutate_ad_group_ads(
            customer_id=self.customer_id, operations=[op]
        )
