
import os

from tavily import TavilyClient

from apps.catalog.services.api_retry import call_with_transient_retries


class TavilyConfigurationError(Exception):
    """Tavily yapılandırmasıyla ilgili hata."""


class TavilySearchError(Exception):
    """Tavily arama veya içerik çıkarma işlemiyle ilgili hata."""


class TavilySearchClient:
    """Tavily Search ve Extract API için servis adaptörü."""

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

        Ham sayfa içeriği Markdown formatında istenir.
        Ham içerik bulunamazsa standart content alanı kullanılabilir.
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Arama sorgusu boş olamaz.")

        if not isinstance(max_results, int) or isinstance(max_results, bool):
            raise ValueError("max_results bir tam sayı olmalıdır.")

        if not 1 <= max_results <= 20:
            raise ValueError("max_results 1 ile 20 arasında olmalıdır.")

        if search_depth not in ("basic", "advanced"):
            raise ValueError(
                "search_depth basic veya advanced olmalıdır."
            )

        try:
            response = call_with_transient_retries(
                lambda: self.client.search(
                    query=query.strip(),
                    search_depth=search_depth,
                    topic="general",
                    max_results=max_results,
                    include_answer=False,
                    include_raw_content="markdown",
                ),
                operation_name="Tavily Search",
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

    def extract(
        self,
        urls,
        extract_depth="basic",
        output_format="markdown",
        timeout=30,
        query=None,
    ):
        """
        Verilen web sayfalarının içeriklerini Tavily Extract ile alır.

        Varsayılan olarak Markdown formatında içerik çıkarılır.
        Birden fazla URL tek istekte gönderilebilir.
        """

        if isinstance(urls, str):
            urls = [urls]

        if not isinstance(urls, (list, tuple)) or not urls:
            raise ValueError("En az bir kaynak URL'si verilmelidir.")

        if len(urls) > 20:
            raise ValueError("Tek istekte en fazla 20 URL gönderilebilir.")

        normalized_urls = []

        for url in urls:
            if not isinstance(url, str) or not url.strip():
                raise ValueError(
                    "Kaynak URL'leri boş olmayan metin değerleri olmalıdır."
                )

            normalized_urls.append(url.strip())

        if extract_depth not in ("basic", "advanced"):
            raise ValueError(
                "extract_depth basic veya advanced olmalıdır."
            )

        if output_format not in ("markdown", "text"):
            raise ValueError(
                "output_format markdown veya text olmalıdır."
            )

        if (
            not isinstance(timeout, (int, float))
            or isinstance(timeout, bool)
            or timeout <= 0
        ):
            raise ValueError("timeout sıfırdan büyük bir sayı olmalıdır.")

        if query is not None and (
            not isinstance(query, str) or not query.strip()
        ):
            raise ValueError("query verilmişse boş olmayan bir metin olmalıdır.")

        try:
            response = call_with_transient_retries(
                lambda: self.client.extract(
                    urls=normalized_urls,
                    extract_depth=extract_depth,
                    format=output_format,
                    timeout=timeout,
                    query=query.strip() if query else None,
                ),
                operation_name="Tavily Extract",
            )

            if not isinstance(response, dict):
                raise TavilySearchError(
                    "Tavily Extract beklenmeyen bir yanıt formatı döndürdü."
                )

            return response

        except TavilySearchError:
            raise
        except Exception as exc:
            raise TavilySearchError(
                "Tavily içerik çıkarma isteği başarısız oldu."
            ) from exc
