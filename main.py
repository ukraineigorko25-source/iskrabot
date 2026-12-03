import asyncio
import datetime
import os
import re
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

OWNER_ID = 123456789012345678
BOT_VERSION = "V9.0 🌱"

# Назви наявних ролей на сервері (можеш змінити під свій сервер)
ROLE_MALE = "Хлопець"
ROLE_FEMALE = "Дівчина"
ROLE_PLAYER = "Гравець"
APPS_REVIEW_CHANNEL = "заявки-лог"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

warnings_db = {}


def is_bot_owner(interaction: discord.Interaction) -> bool:
  return (
      interaction.user.id == OWNER_ID
      or interaction.user.id == interaction.guild.owner_id
  )


def find_existing_role(
    guild: discord.Guild, role_input: str
) -> discord.Role | None:
  """Шукає ТІЛЬКИ вже існуючу роль на сервері за ID, згадкою або назвою."""
  cleaned = role_input.strip()
  mention_match = re.fullmatch(r"<@&(\d+)>", cleaned)
  if mention_match:
    return guild.get_role(int(mention_match.group(1)))
  if cleaned.isdigit():
    return guild.get_role(int(cleaned))

  exact = discord.utils.get(guild.roles, name=cleaned)
  if exact:
    return exact

  lower_name = cleaned.lower()
  for role in guild.roles:
    if role.name.lower() == lower_name:
      return role
  return None


async def send_dm_safe(user: discord.abc.User, embed: discord.Embed):
  try:
    await user.send(embed=embed)
  except Exception:
    pass


async def get_review_channel(
    guild: discord.Guild, fallback_channel: discord.TextChannel
) -> discord.TextChannel:
  for ch in guild.text_channels:
    if APPS_REVIEW_CHANNEL in ch.name.lower():
      return ch
  return fallback_channel


@bot.event
async def on_ready():
  print(f"Бот {bot.user} ({BOT_VERSION}) успішно запущений і готовий до роботи!")
  try:
    activity = discord.CustomActivity(name=f"{BOT_VERSION} • UA Life RP")
    await bot.change_presence(activity=activity)
  except Exception as e:
    print(f"Не вдалося встановити статус: {e}")

  try:
    synced = await bot.tree.sync()
    print(f"Синхронізовано слеш-команд: {len(synced)}")
  except Exception as e:
    print(f"Помилка синхронізації: {e}")


# ==========================================
# 0. СИНХРОНІЗАЦІЯ (/sync) ТА /say
# ==========================================


@bot.tree.command(
    name="sync",
    description="[Тільки для засновника] Оновити та прибрати зайві слеш-команди",
)
async def sync_commands(interaction: discord.Interaction):
  if not is_bot_owner(interaction):
    await interaction.response.send_message(
        "❌ Ця команда доступна лише засновнику бота!", ephemeral=True
    )
    return

  await interaction.response.defer(ephemeral=True)
  try:
    bot.tree.clear_commands(guild=interaction.guild)
    await bot.tree.sync(guild=interaction.guild)
    synced = await bot.tree.sync()
    await interaction.followup.send(
        f"✅ Команди оновлено ({BOT_VERSION})! Активних команд: **{len(synced)}**.",
        ephemeral=True,
    )
  except Exception as e:
    await interaction.followup.send(
        f"❌ Помилка під час синхронізації: `{e}`", ephemeral=True
    )


@bot.tree.command(
    name="say", description="Написати повідомлення від імені бота у вказаний канал"
)
@app_commands.default_permissions(administrator=True)
async def say(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    *,
    text: str,
):
  await interaction.response.defer(ephemeral=True)
  try:
    await channel.send(text)
    await interaction.followup.send(
        f"✅ Повідомлення успішно надіслано в канал {channel.mention}!",
        ephemeral=True,
    )
  except discord.Forbidden:
    await interaction.followup.send(
        f"❌ У бота немає прав писати в канал {channel.mention}.",
        ephemeral=True,
    )
  except Exception as e:
    await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


# ==========================================
# 1. ВИДАЧА ТА ЗНЯТТЯ ІСНУЮЧИХ РОЛЕЙ
# ==========================================


@bot.tree.command(
    name="role_add",
    description="Видати вже існуючу роль учаснику",
)
@app_commands.default_permissions(manage_roles=True)
async def role_add(
    interaction: discord.Interaction,
    member: discord.Member,
    role_name: str,
):
  await interaction.response.defer(ephemeral=True)
  role = find_existing_role(interaction.guild, role_name)
  if role is None:
    await interaction.followup.send(
        f"❌ Роль **{role_name}** не знайдено на сервері. Бот не створює нові"
        " ролі — спочатку створи її вручну в налаштуваннях сервера.",
        ephemeral=True,
    )
    return

  try:
    await member.add_roles(role, reason=f"Видав {interaction.user}")
    await interaction.followup.send(
        f"✅ Учаснику {member.mention} видано роль **{role.name}**.",
        ephemeral=True,
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ Недостатньо прав або роль бота стоїть нижче ролі"
        f" **{role.name}**.",
        ephemeral=True,
    )


@bot.tree.command(
    name="role_remove",
    description="Зняти роль з учасника",
)
@app_commands.default_permissions(manage_roles=True)
async def role_remove(
    interaction: discord.Interaction,
    member: discord.Member,
    role_name: str,
):
  await interaction.response.defer(ephemeral=True)
  role = find_existing_role(interaction.guild, role_name)
  if role is None:
    await interaction.followup.send(
        f"❌ Роль **{role_name}** не знайдено на сервері.", ephemeral=True
    )
    return

  try:
    await member.remove_roles(role, reason=f"Зняв {interaction.user}")
    await interaction.followup.send(
        f"✅ З учасника {member.mention} знято роль **{role.name}**.",
        ephemeral=True,
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ Недостатньо прав або роль бота стоїть нижче ролі"
        f" **{role.name}**.",
        ephemeral=True,
    )


@bot.tree.command(
    name="grant_admin",
    description=(
        "[Тільки для засновника бота] Видати вже існуючу роль учаснику"
    ),
)
async def grant_admin(
    interaction: discord.Interaction,
    member: discord.Member,
    role_name: str,
):
  if not is_bot_owner(interaction):
    await interaction.response.send_message(
        "❌ Ця команда доступна лише засновнику бота!", ephemeral=True
    )
    return

  await interaction.response.defer(ephemeral=True)
  role = find_existing_role(interaction.guild, role_name)
  if role is None:
    await interaction.followup.send(
        f"❌ Роль **{role_name}** не знайдено на сервері. Нова роль не"
        " створювалася.",
        ephemeral=True,
    )
    return

  try:
    await member.add_roles(
        role, reason=f"Видано засновником бота ({interaction.user})"
    )
    await interaction.followup.send(
        f"✅ Учаснику {member.mention} видано існуючу роль **{role.name}**!",
        ephemeral=True,
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ Недостатньо прав у бота! Підніми роль бота вище ролі"
        f" **{role.name}**.",
        ephemeral=True,
    )


# ==========================================
# 2. ВИБІР СТАТІ (ХЛОПЕЦЬ / ДІВЧИНА) З ПРИВАТНИМ КАНАЛОМ
# ==========================================


class GenderChoiceView(discord.ui.View):

  def __init__(self, target_user: discord.Member):
    super().__init__(timeout=None)
    self.target_user = target_user

  async def apply_gender_role(
      self,
      interaction: discord.Interaction,
      chosen_role_name: str,
      other_role_name: str,
  ):
    guild = interaction.guild
    member = (
        interaction.user
        if isinstance(interaction.user, discord.Member)
        else guild.get_member(interaction.user.id)
    )
    chosen_role = find_existing_role(guild, chosen_role_name)
    other_role = find_existing_role(guild, other_role_name)

    if chosen_role is None:
      await interaction.response.send_message(
          f"❌ На сервері немає ролі **{chosen_role_name}**. Створи її вручну.",
          ephemeral=True,
      )
      return

    try:
      if other_role and other_role in member.roles:
        await member.remove_roles(other_role, reason="Зміна статі")
      await member.add_roles(chosen_role, reason="Вибір статі")
      await interaction.response.send_message(
          f"✅ Тобі видано роль **{chosen_role.name}**!", ephemeral=True
      )
    except discord.Forbidden:
      await interaction.response.send_message(
          "❌ Бот не може видати цю роль — перевір позицію ролі бота у списку.",
          ephemeral=True,
      )

  @discord.ui.button(
      label="Хлопець",
      style=discord.ButtonStyle.blurple,
      custom_id="gender_male_btn",
      emoji="👦",
  )
  async def select_male(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.apply_gender_role(interaction, ROLE_MALE, ROLE_FEMALE)

  @discord.ui.button(
      label="Дівчина",
      style=discord.ButtonStyle.red,
      custom_id="gender_female_btn",
      emoji="👧",
  )
  async def select_female(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.apply_gender_role(interaction, ROLE_FEMALE, ROLE_MALE)

  @discord.ui.button(
      label="Закрити канал",
      style=discord.ButtonStyle.grey,
      custom_id="gender_close_channel",
      emoji="🔒",
  )
  async def close_gender_channel(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        "Канал буде видалено через 2 секунди...", ephemeral=True
    )
    await asyncio.sleep(2)
    try:
      await interaction.channel.delete()
    except Exception:
      pass


class GenderStartView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Обрати стать",
      style=discord.ButtonStyle.green,
      custom_id="open_gender_private_channel",
      emoji="⚧️",
  )
  async def open_gender_channel(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, manage_channels=True
        ),
    }

    try:
      private_channel = await guild.create_text_channel(
          name=f"стать-{interaction.user.name}",
          overwrites=overwrites,
          reason="Приватний канал вибору статі",
      )

      embed = discord.Embed(
          title="⚧️ Вибір статі",
          description=(
              f"Привіт, {interaction.user.mention}! Оберіть свою стать кнопкою"
              " нижче. Бот видасть наявну роль на сервері."
          ),
          color=discord.Color.blurple(),
      )
      await private_channel.send(
          content=interaction.user.mention,
          embed=embed,
          view=GenderChoiceView(interaction.user),
      )
      await interaction.followup.send(
          f"✅ Створено твій приватний канал: {private_channel.mention}",
          ephemeral=True,
      )
    except discord.Forbidden:
      await interaction.followup.send(
          "❌ У бота немає права **Керування каналами** для створення"
          " приватного каналу.",
          ephemeral=True,
      )
    except Exception as e:
      await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


@bot.tree.command(
    name="setup_gender",
    description="Надіслати панель вибору статі (Хлопець / Дівчина)",
)
@app_commands.default_permissions(administrator=True)
async def setup_gender(interaction: discord.Interaction):
  await interaction.response.defer(ephemeral=True)
  embed = discord.Embed(
      title="⚧️ Вибір статі на сервері",
      description=(
          "Натисніть **Обрати стать**, щоб відкрити окремий приватний канал із"
          " кнопками **Хлопець** та **Дівчина**."
      ),
      color=discord.Color.green(),
  )
  try:
    await interaction.channel.send(embed=embed, view=GenderStartView())
    await interaction.followup.send(
        "✅ Панель вибору статі надіслано!", ephemeral=True
    )
  except discord.Forbidden:
    await interaction.followup.send(
        "❌ У бота немає прав надіслати повідомлення в цей канал.",
        ephemeral=True,
    )
  except Exception as e:
    await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


# ==========================================
# 3. ЗАЯВКИ (ГРАВЕЦЬ / ФРАКЦІЯ GTA / ЗНЯТТЯ РОЛІ)
# ==========================================


class ApplicationDecisionView(discord.ui.View):

  def __init__(
      self,
      applicant: discord.Member,
      role_name: str,
      mode: str = "add",
  ):
    super().__init__(timeout=None)
    self.applicant = applicant
    self.role_name = role_name
    self.mode = mode  # "add" або "remove"

  @discord.ui.button(
      label="Схвалити",
      style=discord.ButtonStyle.green,
      custom_id="app_approve",
      emoji="✅",
  )
  async def approve(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    role = find_existing_role(interaction.guild, self.role_name)
    if role is None:
      await interaction.response.send_message(
          f"❌ Роль **{self.role_name}** не знайдено на сервері.",
          ephemeral=True,
      )
      return

    try:
      if self.mode == "add":
        await self.applicant.add_roles(
            role, reason=f"Схвалено заявку ({interaction.user})"
        )
        action_msg = f"✅ Вашу заявку схвалено! Видано роль **{role.name}**."
      else:
        await self.applicant.remove_roles(
            role, reason=f"Схвалено зняття ролі ({interaction.user})"
        )
        action_msg = (
            f"✅ Заявку на зняття ролі схвалено! Знято роль **{role.name}**."
        )

      await send_dm_safe(
          self.applicant,
          discord.Embed(
              title="📋 Результат заявки",
              description=action_msg,
              color=discord.Color.green(),
          ),
      )
      await interaction.response.send_message(
          f"✅ Заявку оброблено для {self.applicant.mention} ({role.name}).",
          ephemeral=False,
      )
    except discord.Forbidden:
      await interaction.response.send_message(
          "❌ Бот не має прав видати/зняти цю роль.", ephemeral=True
      )

  @discord.ui.button(
      label="Відхилити",
      style=discord.ButtonStyle.red,
      custom_id="app_deny",
      emoji="❌",
  )
  async def deny(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await send_dm_safe(
        self.applicant,
        discord.Embed(
            title="📋 Результат заявки",
            description=(
                f"❌ Вашу заявку щодо ролі **{self.role_name}** було відхилено."
            ),
            color=discord.Color.red(),
        ),
    )
    await interaction.response.send_message(
        f"❌ Заявку {self.applicant.mention} відхилено.", ephemeral=False
    )


class PlayerRoleModal(discord.ui.Modal, title="Заявка на роль гравця"):
  nickname = discord.ui.TextInput(
      label="Ваш нікнейм",
      placeholder="Наприклад: Igor_Storm",
      required=True,
  )
  about = discord.ui.TextInput(
      label="Коротко про себе / досвід",
      style=discord.TextStyle.paragraph,
      required=True,
      max_length=600,
  )

  async def on_submit(self, interaction: discord.Interaction):
    review_ch = await get_review_channel(interaction.guild, interaction.channel)
    embed = discord.Embed(
        title="🎮 Заявка на роль гравця", color=discord.Color.blurple()
    )
    embed.add_field(
        name="Користувач", value=interaction.user.mention, inline=True
    )
    embed.add_field(name="Нікнейм", value=self.nickname.value, inline=True)
    embed.add_field(name="Інформація", value=self.about.value, inline=False)
    await review_ch.send(
        embed=embed,
        view=ApplicationDecisionView(
            interaction.user, ROLE_PLAYER, mode="add"
        ),
    )
    await interaction.response.send_message(
        "✅ Заявку на роль гравця надіслано на перевірку!", ephemeral=True
    )


class GtaFactionModal(discord.ui.Modal, title="GTA • Заявка на роль фракції"):
  faction_name = discord.ui.TextInput(
      label="Назва фракції",
      placeholder="Наприклад: НПУ / СБУ / ЗСУ",
      required=True,
  )
  rp_details = discord.ui.TextInput(
      label="Ігровий нік, звання / підрозділ та причина",
      style=discord.TextStyle.paragraph,
      required=True,
      max_length=800,
  )

  async def on_submit(self, interaction: discord.Interaction):
    review_ch = await get_review_channel(interaction.guild, interaction.channel)
    embed = discord.Embed(
        title="🚓 GTA • Заявка на роль фракції", color=discord.Color.gold()
    )
    embed.add_field(
        name="Користувач", value=interaction.user.mention, inline=True
    )
    embed.add_field(
        name="Фракція (роль на сервері)",
        value=self.faction_name.value,
        inline=True,
    )
    embed.add_field(name="Деталі", value=self.rp_details.value, inline=False)
    await review_ch.send(
        embed=embed,
        view=ApplicationDecisionView(
            interaction.user, self.faction_name.value, mode="add"
        ),
    )
    await interaction.response.send_message(
        "✅ Заявку на роль фракції надіслано!", ephemeral=True
    )


class RemoveRoleModal(discord.ui.Modal, title="Заявка на зняття ролі"):
  role_to_remove = discord.ui.TextInput(
      label="Назва ролі, яку потрібно зняти",
      placeholder="Наприклад: Гравець або назва фракції",
      required=True,
  )
  reason = discord.ui.TextInput(
      label="Причина зняття ролі",
      style=discord.TextStyle.paragraph,
      required=True,
      max_length=500,
  )

  async def on_submit(self, interaction: discord.Interaction):
    review_ch = await get_review_channel(interaction.guild, interaction.channel)
    embed = discord.Embed(
        title="📤 Заявка на зняття ролі", color=discord.Color.orange()
    )
    embed.add_field(
        name="Користувач", value=interaction.user.mention, inline=True
    )
    embed.add_field(
        name="Роль для зняття", value=self.role_to_remove.value, inline=True
    )
    embed.add_field(name="Причина", value=self.reason.value, inline=False)
    await review_ch.send(
        embed=embed,
        view=ApplicationDecisionView(
            interaction.user, self.role_to_remove.value, mode="remove"
        ),
    )
    await interaction.response.send_message(
        "✅ Заявку на зняття ролі надіслано!", ephemeral=True
    )


class PlayerAppView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Заявка на роль гравця",
      style=discord.ButtonStyle.green,
      custom_id="app_player_btn",
      emoji="🎮",
  )
  async def player_app(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(PlayerRoleModal())

  @discord.ui.button(
      label="Зняти роль",
      style=discord.ButtonStyle.red,
      custom_id="remove_role_player_panel",
      emoji="📤",
  )
  async def remove_role(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(RemoveRoleModal())


class GtaProjectAppView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Роль гравця GTA",
      style=discord.ButtonStyle.green,
      custom_id="gta_player_role_btn",
      emoji="🎮",
  )
  async def gta_player_role(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(PlayerRoleModal())

  @discord.ui.button(
      label="Роль фракції GTA",
      style=discord.ButtonStyle.blurple,
      custom_id="gta_faction_role_btn",
      emoji="🚓",
  )
  async def gta_faction_role(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(GtaFactionModal())

  @discord.ui.button(
      label="Зняти роль",
      style=discord.ButtonStyle.red,
      custom_id="gta_remove_role_btn",
      emoji="📤",
  )
  async def gta_remove_role(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(RemoveRoleModal())


@bot.tree.command(
    name="setup_player_app",
    description="Надіслати панель заявок на роль гравця та зняття ролі",
)
@app_commands.default_permissions(administrator=True)
async def setup_player_app(interaction: discord.Interaction):
  await interaction.response.defer(ephemeral=True)
  embed = discord.Embed(
      title="🎮 Заявки на роль гравця",
      description="Оберіть дію кнопкою нижче.",
      color=discord.Color.blurple(),
  )
  try:
    await interaction.channel.send(embed=embed, view=PlayerAppView())
    await interaction.followup.send(
        "✅ Панель заявок надіслано!", ephemeral=True
    )
  except Exception as e:
    await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


@bot.tree.command(
    name="setup_gta_app",
    description="Надіслати панель заявок GTA (гравець, фракція, зняття ролі)",
)
@app_commands.default_permissions(administrator=True)
async def setup_gta_app(interaction: discord.Interaction):
  await interaction.response.defer(ephemeral=True)
  embed = discord.Embed(
      title="🇺🇦 UA Life RP • Заявки на ролі GTA",
      description=(
          "Оберіть потрібну кнопку: **Роль гравця GTA**, **Роль фракції"
          " GTA** або **Зняти роль**."
      ),
      color=discord.Color.gold(),
  )
  try:
    await interaction.channel.send(embed=embed, view=GtaProjectAppView())
    await interaction.followup.send(
        "✅ Панель заявок GTA надіслано!", ephemeral=True
    )
  except Exception as e:
    await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


# ==========================================
# 4. ТІКЕТИ З ВЗЯТТЯМ, ПЕРЕДАЧЕЮ ТА ОЦІНКОЮ
# ==========================================


class TicketView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Створити тікет",
      style=discord.ButtonStyle.green,
      custom_id="create_ticket",
      emoji="🎟️",
  )
  async def create_ticket(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, manage_channels=True
        ),
    }

    try:
      ticket_channel = await guild.create_text_channel(
          f"тікет-{interaction.user.name}", overwrites=overwrites
      )
      await ticket_channel.send(
          f"Вітаю, {interaction.user.mention}! Опишіть вашу проблему."
          " Модерація скоро відповість.",
          view=TicketManageView(),
      )
      await interaction.followup.send(
          f"Ваш тікет створено: {ticket_channel.mention}!", ephemeral=True
      )
    except Exception as e:
      await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


class TicketFeedbackView(discord.ui.View):

  def __init__(self, ticket_author: discord.Member, channel_name: str):
    super().__init__(timeout=60)
    self.ticket_author = ticket_author
    self.channel_name = channel_name

  async def send_log_to_dm(self, rating: str, interaction: discord.Interaction):
    embed = discord.Embed(
        title="🔒 Закритий тікет — Звіт та Оцінка",
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="📁 Назва тікета", value=self.channel_name, inline=False
    )
    embed.add_field(
        name="👤 Створив", value=self.ticket_author.mention, inline=True
    )
    embed.add_field(name="⭐ Оцінка", value=rating, inline=True)
    embed.set_footer(text=f"Архів логів безпеки Varta UA • {BOT_VERSION}")
    await send_dm_safe(self.ticket_author, embed)
    await send_dm_safe(interaction.user, embed)

  @discord.ui.button(
      label="Відмінно ⭐", style=discord.ButtonStyle.green, custom_id="rate_5"
  )
  async def rate_great(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.send_log_to_dm("Відмінно ⭐", interaction)
    await interaction.response.send_message(
        "Дякуємо за оцінку! Канал буде видалено.", ephemeral=True
    )
    await asyncio.sleep(2)
    try:
      await interaction.channel.delete()
    except Exception:
      pass

  @discord.ui.button(
      label="Середньо ⚡",
      style=discord.ButtonStyle.blurple,
      custom_id="rate_3",
  )
  async def rate_mid(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.send_log_to_dm("Середньо ⚡", interaction)
    await interaction.response.send_message(
        "Дякуємо за відгук! Канал буде видалено.", ephemeral=True
    )
    await asyncio.sleep(2)
    try:
      await interaction.channel.delete()
    except Exception:
      pass

  @discord.ui.button(
      label="Погано ❌", style=discord.ButtonStyle.red, custom_id="rate_1"
  )
  async def rate_bad(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.send_log_to_dm("Погано ❌", interaction)
    await interaction.response.send_message(
        "Дякуємо за відгук! Канал буде видалено.", ephemeral=True
    )
    await asyncio.sleep(2)
    try:
      await interaction.channel.delete()
    except Exception:
      pass


class TicketManageView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="Взяти тікет",
      style=discord.ButtonStyle.green,
      custom_id="claim_ticket",
      emoji="🙋‍♂️",
  )
  async def claim_ticket(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        f"✅ Тікет взяв у роботу модератор: {interaction.user.mention}"
    )

  @discord.ui.button(
      label="Передати модератору",
      style=discord.ButtonStyle.blurple,
      custom_id="transfer_mod",
      emoji="🛡️",
  )
  async def transfer_mod(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    role = find_existing_role(
        interaction.guild, "Команда Модерації (Discord)"
    )
    mention = role.mention if role else "@Команда Модерації (Discord)"
    await interaction.response.send_message(
        f"📢 Тікет передано до складу модерації: {mention}"
    )

  @discord.ui.button(
      label="Передати Discord Manager",
      style=discord.ButtonStyle.grey,
      custom_id="transfer_higher_mod",
      emoji="⭐",
  )
  async def transfer_higher_mod(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    role = find_existing_role(interaction.guild, "Discord Manager")
    mention = role.mention if role else "@Discord Manager"
    await interaction.response.send_message(
        f"🚨 Тікет передано вищому керівництву: {mention}"
    )

  @discord.ui.button(
      label="Закрити тікет",
      style=discord.ButtonStyle.red,
      custom_id="close_ticket",
      emoji="🔒",
  )
  async def close_ticket(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    feedback_view = TicketFeedbackView(
        ticket_author=interaction.user, channel_name=interaction.channel.name
    )
    await interaction.response.send_message(
        "🔒 **Тікет закрито.** Оберіть оцінку роботи модерації нижче:",
        view=feedback_view,
        ephemeral=False,
    )


@bot.tree.command(
    name="setup_tickets", description="Надіслати панель створення тікетів у канал"
)
@app_commands.default_permissions(administrator=True)
async def setup_tickets(interaction: discord.Interaction):
  await interaction.response.defer(ephemeral=True)
  embed = discord.Embed(
      title="🎟️ Система підтримки та тікетів",
      description="Натисніть кнопку нижче, щоб відкрити приватний тікет.",
      color=discord.Color.blurple(),
  )
  try:
    await interaction.channel.send(embed=embed, view=TicketView())
    await interaction.followup.send(
        "Панель тікетів надіслано в цей канал!", ephemeral=True
    )
  except Exception as e:
    await interaction.followup.send(f"❌ Помилка: `{e}`", ephemeral=True)


# ==========================================
# 5. ВИКЛИК МОДЕРАЦІЇ (/report) ТА ПОКАРАННЯ
# ==========================================


async def send_punishment_log(guild: discord.Guild, text: str):
  for channel in guild.text_channels:
    if "видача-покарань" in channel.name.lower():
      try:
        await channel.send(text)
        break
      except Exception:
        pass


@bot.tree.command(
    name="report", description="Екстрено викликати модерацію через порушення"
)
async def report(interaction: discord.Interaction, *, reason: str):
  await interaction.response.send_message(
      "✅ Виклик модераторів успішно надіслано!", ephemeral=True
  )
  embed = discord.Embed(
      title="🚨 Екстрений виклик модерації", color=discord.Color.red()
  )
  embed.add_field(
      name="Хто викликав", value=interaction.user.mention, inline=True
  )
  embed.add_field(
      name="Поточний канал", value=interaction.channel.mention, inline=True
  )
  embed.add_field(name="Причина / Ситуація", value=reason, inline=False)
  role = find_existing_role(interaction.guild, "Команда Модерації (Discord)")
  mention = role.mention if role else "@Команда Модерації (Discord)"
  await interaction.channel.send(
      f"{mention} Увага, зафіксовано виклик модерації!", embed=embed
  )


@bot.tree.command(name="ban", description="Забанити учасника на сервері")
@app_commands.default_permissions(ban_members=True)
async def ban(
    interaction: discord.Interaction,
    member: discord.Member,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  try:
    dm_embed = discord.Embed(
        title="🔨 Вас було заблоковано", color=discord.Color.red()
    )
    dm_embed.add_field(name="Сервер", value=interaction.guild.name, inline=False)
    dm_embed.add_field(
        name="Модератор", value=interaction.user.mention, inline=True
    )
    dm_embed.add_field(name="Причина", value=reason, inline=False)
    await send_dm_safe(member, dm_embed)

    await member.ban(reason=reason)
    await interaction.followup.send(
        f"✅ Користувача {member.mention} успішно забанено.", ephemeral=True
    )
    await send_punishment_log(
        interaction.guild,
        f"🔨 Модератор {interaction.user.mention} забанив"
        f" {member.mention}.\n📝 **Причина:** {reason}",
    )
  except Exception as e:
    await interaction.followup.send(
        f"❌ Не вдалося забанити гравця: `{e}`", ephemeral=True
    )


@bot.tree.command(name="unban", description="Розбанити користувача за ID")
@app_commands.default_permissions(ban_members=True)
async def unban(
    interaction: discord.Interaction,
    user_id: str,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  try:
    uid = int(user_id.strip())
    user = await bot.fetch_user(uid)
    await interaction.guild.unban(user, reason=reason)
    await interaction.followup.send(
        f"✅ Користувача **{user}** (`{uid}`) розбанено.", ephemeral=True
    )
    await send_punishment_log(
        interaction.guild,
        f"🔓 Модератор {interaction.user.mention} зняв бан з **{user}**"
        f" (`{uid}`).\n📝 **Причина:** {reason}",
    )
  except ValueError:
    await interaction.followup.send(
        "❌ Вкажіть коректний числовий ID користувача.", ephemeral=True
    )
  except Exception as e:
    await interaction.followup.send(
        f"❌ Не вдалося зняти бан: `{e}`", ephemeral=True
    )


@bot.tree.command(name="mute", description="Видати тайм-аут (мут) учаснику")
@app_commands.default_permissions(moderate_members=True)
async def mute(
    interaction: discord.Interaction,
    member: discord.Member,
    minutes: int,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  try:
    if minutes <= 0:
      await interaction.followup.send(
          "❌ Кількість хвилин має бути більшою за 0.", ephemeral=True
      )
      return
    until = discord.utils.utcnow() + datetime.timedelta(minutes=minutes)
    await member.timeout(until, reason=reason)

    dm_embed = discord.Embed(
        title="🔇 Вам видано мут", color=discord.Color.orange()
    )
    dm_embed.add_field(name="Сервер", value=interaction.guild.name, inline=False)
    dm_embed.add_field(
        name="Модератор", value=interaction.user.mention, inline=True
    )
    dm_embed.add_field(
        name="Тривалість", value=f"{minutes} хв.", inline=True
    )
    dm_embed.add_field(name="Причина", value=reason, inline=False)
    await send_dm_safe(member, dm_embed)

    await interaction.followup.send(
        f"🔇 Учаснику {member.mention} видано мут на {minutes} хв.",
        ephemeral=True,
    )
    await send_punishment_log(
        interaction.guild,
        f"🔨 Модератор {interaction.user.mention} замутив {member.mention} на"
        f" **{minutes} хв.**\n📝 **Причина:** {reason}",
    )
  except Exception as e:
    await interaction.followup.send(
        f"❌ Не вдалося видати мут: `{e}`", ephemeral=True
    )


@bot.tree.command(name="unmute", description="Зняти тайм-аут (мут) з учасника")
@app_commands.default_permissions(moderate_members=True)
async def unmute(
    interaction: discord.Interaction,
    member: discord.Member,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  try:
    await member.timeout(None, reason=reason)
    await interaction.followup.send(
        f"🔊 Знято мут з користувача {member.mention}.", ephemeral=True
    )
    await send_punishment_log(
        interaction.guild,
        f"🔊 Модератор {interaction.user.mention} зняв мут з"
        f" {member.mention}.\n📝 **Причина:** {reason}",
    )
  except Exception as e:
    await interaction.followup.send(
        f"❌ Не вдалося зняти мут: `{e}`", ephemeral=True
    )


@bot.tree.command(name="warn", description="Видати попередження учаснику")
@app_commands.default_permissions(kick_members=True)
async def warn(
    interaction: discord.Interaction,
    member: discord.Member,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  user_id = member.id
  if user_id not in warnings_db:
    warnings_db[user_id] = []
  warnings_db[user_id].append(reason)
  count = len(warnings_db[user_id])

  dm_embed = discord.Embed(
      title="⚠️ Вам видано попередження", color=discord.Color.yellow()
  )
  dm_embed.add_field(name="Сервер", value=interaction.guild.name, inline=False)
  dm_embed.add_field(
      name="Модератор", value=interaction.user.mention, inline=True
  )
  dm_embed.add_field(name="Всього варнів", value=str(count), inline=True)
  dm_embed.add_field(name="Причина", value=reason, inline=False)
  await send_dm_safe(member, dm_embed)

  await interaction.followup.send(
      f"⚠️ Учаснику {member.mention} видано попередження (всього: {count}).",
      ephemeral=True,
  )
  await send_punishment_log(
      interaction.guild,
      f"⚠️ Модератор {interaction.user.mention} видав попередження гравцю"
      f" {member.mention} (Всього: {count}).\n📝 **Причина:** {reason}",
  )


@bot.tree.command(
    name="unwarn", description="Зняти останнє попередження (варн) з учасника"
)
@app_commands.default_permissions(kick_members=True)
async def unwarn(
    interaction: discord.Interaction,
    member: discord.Member,
    *,
    reason: str = "Причина не вказана",
):
  await interaction.response.defer(ephemeral=True)
  user_id = member.id
  if not warnings_db.get(user_id):
    await interaction.followup.send(
        f"❌ У користувача {member.mention} немає активних попереджень.",
        ephemeral=True,
    )
    return

  warnings_db[user_id].pop()
  count = len(warnings_db[user_id])
  await interaction.followup.send(
      f"✅ Знято попередження з {member.mention}. Залишилось варнів: {count}.",
      ephemeral=True,
  )
  await send_punishment_log(
      interaction.guild,
      f"🧹 Модератор {interaction.user.mention} зняв варн з"
      f" {member.mention} (Залишилось: {count}).\n📝 **Причина:** {reason}",
  )


@bot.tree.command(name="warnlog", description="Переглянути історію варнів гравця")
@app_commands.default_permissions(kick_members=True)
async def warnlog(interaction: discord.Interaction, member: discord.Member):
  user_id = member.id
  user_warns = warnings_db.get(user_id, [])
  if not user_warns:
    await interaction.response.send_message(
        f"У користувача {member.mention} немає попереджень.", ephemeral=True
    )
    return

  desc = "\n".join([f"{i+1}. {r}" for i, r in enumerate(user_warns)])
  embed = discord.Embed(
      title=f"📜 Історія попереджень: {member.name}",
      description=desc,
      color=discord.Color.orange(),
  )
  await interaction.response.send_message(embed=embed, ephemeral=True)


TOKEN = os.getenv("DISCORD_TOKEN")
if TOKEN:
  bot.run(TOKEN)
else:
  print("ПОМИЛКА: Не знайдено токен Discord!")
