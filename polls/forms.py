from django import forms

MIN_OPTIONS = 2
MAX_OPTIONS = 5
OPTION_MAX_LENGTH = 80


def turkish_lower(text):
    return text.replace("İ", "i").replace("I", "ı").lower()


class PollForm(forms.Form):
    question = forms.CharField(label="Soru", min_length=10, max_length=140)
    description = forms.CharField(
        label="Açıklama (isteğe bağlı)", max_length=280, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )

    # Seçenekler tekrar eden "option" alanı olarak gelir; böylece fazladan gönderilenler sessizce yok sayılmaz.
    def clean(self):
        cleaned = super().clean()
        options = [text.strip() for text in self.data.getlist("option") if text.strip()]

        # Bu alanlar CharField'dan geçmediği için NUL denetimi burada; Postgres bu karakteri saklayamaz.
        if any("\x00" in text for text in options):
            self.add_error(None, "Seçeneklerde geçersiz bir karakter var.")
        elif len(options) < MIN_OPTIONS:
            self.add_error(None, "En az 2 seçenek gerekli.")
        elif len(options) > MAX_OPTIONS:
            self.add_error(None, "En fazla 5 seçenek ekleyebilirsin.")
        elif any(len(text) > OPTION_MAX_LENGTH for text in options):
            self.add_error(None, "Seçenekler en fazla 80 karakter olabilir.")
        elif len({turkish_lower(text) for text in options}) != len(options):
            self.add_error(None, "Aynı seçeneği iki kez yazamazsın.")

        cleaned["options"] = options
        return cleaned

    @property
    def option_values(self):
        values = self.data.getlist("option")[:MAX_OPTIONS] if self.is_bound else []
        return values + [""] * (MIN_OPTIONS - len(values))
