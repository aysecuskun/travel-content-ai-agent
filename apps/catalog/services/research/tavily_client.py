
import os

from tavily import TavilyClient


class TavilyConfigurationError(Exception):
    """Tavily yapılandırmasıyla ilgili hata."""


class TavilySearchError(Exception):
    """Tavily arama işlemiyle ilgili hata."""


class TavilySearchClient:
    """Tavily Search API için sağlayıcı bağımsız servis adaptörü."""

    def __init__(self):
        api_key = os.getenv("TAVILY_API_KEY")

        if not api_key:
            raise TavilyConfigurationError(
                "TAVILY_API_KEY ortam değişkeninde bulunamadı."
            )

        self.client = TavilyClient(api_key=api_key)

    def search(
        self,
        query,
        max_results=5,
        search_depth="basic",
    ):
        """
        Web'de arama yapar ve Tavily yanıtını döndürür.

        Ham sonuçlar henüz veritabanına kaydedilmez.
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Arama sorgusu boş olamaz.")

        if not 1 <= max_results <= 20:
            raise ValueError("max_results 1 ile 20 arasında olmalıdır.")

        if search_depth not in ("basic", "advanced"):
            raise ValueError(
                "search_depth basic veya advanced olmalıdır."
            )

        try:
            response = self.client.search(
                query=query.strip(),
                search_depth=search_depth,
                topic="general",
                max_results=max_results,
                include_answer=False,
                include_raw_content=False,
            )

            if not isinstance(response, dict):
                raise TavilySearchError(
                    "Tavily beklenmeyen bir yanıt formatı döndürdü."
                )

            return response

        except TavilySearchError:
            raise
        except Exception as exc:
            raise TavilySearchError(
                "Tavily arama isteği başarısız oldu."
            ) from exc
