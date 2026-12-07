try:
    from siphashc import siphash
except ImportError:  # на сервере нет C-расширения — та же SipHash-2-4 на Python
    import struct

    def siphash(key, data):
        if isinstance(key, str):
            key = key.encode()
        if isinstance(data, str):
            data = data.encode()
        key = key[:16].ljust(16, b"\x00")
        mask = 0xFFFFFFFFFFFFFFFF

        def rotl(x, b):
            return ((x << b) | (x >> (64 - b))) & mask

        k0, k1 = struct.unpack("<QQ", key)
        v0 = k0 ^ 0x736F6D6570736575
        v1 = k1 ^ 0x646F72616E646F6D
        v2 = k0 ^ 0x6C7967656E657261
        v3 = k1 ^ 0x7465646279746573

        def rounds(n):
            nonlocal v0, v1, v2, v3
            for _ in range(n):
                v0 = (v0 + v1) & mask
                v1 = rotl(v1, 13) ^ v0
                v0 = rotl(v0, 32)
                v2 = (v2 + v3) & mask
                v3 = rotl(v3, 16) ^ v2
                v0 = (v0 + v3) & mask
                v3 = rotl(v3, 21) ^ v0
                v2 = (v2 + v1) & mask
                v1 = rotl(v1, 17) ^ v2
                v2 = rotl(v2, 32)

        tail = len(data) % 8
        for (m,) in struct.iter_unpack("<Q", data[: len(data) - tail]):
            v3 ^= m
            rounds(2)
            v0 ^= m
        m = (len(data) & 0xFF) << 56
        for i, c in enumerate(data[len(data) - tail :]):
            m |= c << (8 * i)
        v3 ^= m
        rounds(2)
        v0 ^= m
        v2 ^= 0xFF
        rounds(4)
        return v0 ^ v1 ^ v2 ^ v3


from odoo import _, api, models
from odoo.exceptions import UserError

DEFAULT_WEBLATE_ADDRESS = "weblate.rudoo.ru"
DEFAULT_WEBLATE_PROTOCOL = "https"
DEFAULT_WEBLATE_PROJECT_ALIAS = "testovyj-proekt"


def raw_hash(*parts: str) -> int:
    """Calculate checksum identifying translation."""
    if not parts:
        data = ""
    elif len(parts) == 1:
        data = parts[0]
    else:
        data = "".join(part for part in parts)
    return siphash("Weblate Sip Hash", data)


def calculate_checksum(*parts: str):
    """Calculate siphashc checksum for given strings."""
    return format(raw_hash(*parts), "016x")


class TranslationHelper(models.AbstractModel):
    _name = "translation.service"
    _description = "Translation Helper"

    @api.model
    def get_action(self, data=None):
        model_name = data.get("resModel")
        field_name = data.get("field", {}).get("name")
        # Use current user's language as the default language (Odoo 19 compatible)
        default_lang = self.env.user.lang
        query = """
            SELECT field_description
            FROM ir_model_fields
            WHERE model = %s AND name = %s
        """
        self.env.cr.execute(query, [model_name, field_name])
        translation_field_data = self.env.cr.fetchone()
        current_user_language = self.env.context.get("lang", default_lang)
        translation_value = translation_field_data[0].get(current_user_language)
        term_to_translate = translation_field_data[0].get(default_lang)
        if not term_to_translate:
            term_to_translate = data.get("label")
        data["translation_field_data"] = translation_field_data[0]

        field = (
            self.env["ir.model.fields"]
            .sudo()
            .search([("model", "=", model_name), ("name", "=", field_name)])
        )
        if not field:
            raise UserError(
                _("Field '%s' not found on model '%s'.") % (field_name, model_name)
            )
        # field.modules may be empty or a comma-separated string in Odoo 19
        if field.modules:
            module_names_list = field.modules.split(", ")
        else:
            module_names_list = []
        checksum = calculate_checksum(term_to_translate)

        weblate_address = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "translation_helper.translation_weblate_server_address",
                default=DEFAULT_WEBLATE_ADDRESS,
            )
        )
        weblate_protocol = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "translation_helper.translation_weblate_server_protocol",
                default=DEFAULT_WEBLATE_PROTOCOL,
            )
        )
        weblate_project_alias = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(
                "translation_helper.translation_weblate_project_alias",
                default=DEFAULT_WEBLATE_PROJECT_ALIAS,
            )
        )
        weblate_project_language = (
            self.env["res.lang"]
            .sudo()
            .search(
                [
                    ("code", "=", current_user_language),
                    "|",
                    ("active", "=", True),
                    ("active", "=", False),
                ]
            )
        )
        for module_name in module_names_list:
            url_for_module = f"{weblate_protocol}://{weblate_address}/translate/{weblate_project_alias}/{module_name}/{weblate_project_language.iso_code}/?checksum={checksum}"
        wizard_record = (
            self.env["translation.helper.wizard"]
            .sudo()
            .create(
                {
                    "weblate_link": url_for_module,
                    "term_value": term_to_translate,
                    "language_id": weblate_project_language.id,
                    "translation_value": translation_value,
                    "modules": field.modules,
                    "metadata": data,
                }
            )
        )
        window_action = {
            "name": _("Write your translation"),
            "target": "new",
            "view_mode": "form",
            "res_model": "translation.helper.wizard",
            "type": "ir.actions.act_window",
            "res_id": wizard_record.id,
            "views": [
                [
                    self.env.ref(
                        "translation_helper.translation_helper_wizard_form"
                    ).id,
                    "form",
                ]
            ],
        }
        return window_action
