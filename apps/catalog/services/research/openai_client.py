
import os

from openai import OpenAI


class OpenAIConfigurationError(Exception):
    """OpenAI yapılandırmasıyla ilgili hata."""


class OpenAIResponseError(Exception):
    """OpenAI yanıtı veya API isteğiyle ilgili hata."""


class OpenAIJSONClient:
    """
    OpenAI Responses API için JSON üreten sağlayıcı adaptörü.

    Candidate Generator içerisindeki LLMClient arayüzünü uygular.
    """

    DEFAULT_MODEL = "gpt-6-luna"
    DEFAULT_MAX_OUTPUT_TOKENS = 3500
    REQUEST_TIMEOUT_SECONDS = 45

    def __init__(
        self,
        model=None,
        max_output_tokens=None,
    ):
        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            raise OpenAIConfigurationError(
                "OPENAI_API_KEY ortam değişkeninde bulunamadı."
            )

        self.model = model or os.getenv(
            "OPENAI_MODEL",
            self.DEFAULT_MODEL,
        )

        if not isinstance(self.model, str) or not self.model.strip():
            raise OpenAIConfigurationError(
                "Geçerli bir OpenAI model adı belirtilmelidir."
            )

        if max_output_tokens is None:
            max_output_tokens = self.DEFAULT_MAX_OUTPUT_TOKENS

        if (
            not isinstance(max_output_tokens, int)
            or isinstance(max_output_tokens, bool)
            or not 256 <= max_output_tokens <= 4096
        ):
            raise OpenAIConfigurationError(
                "max_output_tokens 256 ile 4096 arasında olmalıdır."
            )

        self.max_output_tokens = max_output_tokens

        self.client = OpenAI(
            api_key=api_key,
            max_retries=2,
            timeout=self.REQUEST_TIMEOUT_SECONDS,
        )

    def generate_json(self, system_prompt, user_prompt):
        """
        OpenAI'den JSON formatında yanıt alır.

        OpenAI SDK geçici API hatalarını en fazla iki kez yeniden dener.\n        Agent/workflow bütünü tekrarlanmaz.
        API yanıtı veritabanına veya dosyaya kaydedilmez.
        """

        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise ValueError("System prompt boş olamaz.")

        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise ValueError("User prompt boş olamaz.")

        json_instructions = (
            system_prompt.rstrip()
            + "\n\nYanıt biçimi: Geçerli bir JSON nesnesi üret. "
            "Yanıtın tamamı JSON olmalı; Markdown veya açıklama ekleme."
        )

        json_user_prompt = (
            "Please provide the response as valid JSON.\n\n"
            + user_prompt
        )

        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=json_instructions,
                input=json_user_prompt,
                max_output_tokens=self.max_output_tokens,
                text={
                    "format": {
                        "type": "json_object",
                    }
                },
                store=False,
            )

        except Exception as exc:
            raise OpenAIResponseError(
                "OpenAI API isteği başarısız oldu. "
                f"Neden: {type(exc).__name__}: {exc}"
            ) from exc

        if response.status != "completed":
            incomplete_details = getattr(
                response,
                "incomplete_details",
                None,
            )

            reason = getattr(
                incomplete_details,
                "reason",
                None,
            )

            if reason == "max_output_tokens":
                raise OpenAIResponseError(
                    "OpenAI yanıtı çıktı token sınırına ulaştığı "
                    "için tamamlanamadı."
                )

            raise OpenAIResponseError(
                "OpenAI yanıtı tamamlanmadı."
            )

        output_text = response.output_text

        if not isinstance(output_text, str) or not output_text.strip():
            raise OpenAIResponseError(
                "OpenAI boş veya okunamayan bir yanıt döndürdü."
            )

        return output_text
