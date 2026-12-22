import discord
from auction.auc_buttons import restore_active_auctions
from core import ANSWERS_IF_NO_ROLE, APPLICATION_CHANNEL_ID, INDEX_CLASS_ROLE, settings
from core.orm import async_orm, role_app_orm
from discord import TextChannel
from loguru import logger
from pve_application.discord_ui import (
    AddMemberToListButtonPve,
    NotificationButton,
    PublishListButton,
    PveAppButton,
    StopAppButton,
)
from randomaizer.randomaizer import RandomButton
from rcd_aplication.rcd_aplication import (
    AddMemberToListButton,
    CreateRCDList,
    PrivateMessageView,
    RCDButton,
    StartRCDButton,
)
from rcd_aplication.rcd_list_state import import_legacy_rcd_list
from rename_request.rename_request import AccessDeniedView, RenameButton
from role_application.role_application import (
    ApplicationButton,
    RoleButton,
    has_required_role,
)
from set_group.set_group import EditGroupButton, SetGroupButton

logger.remove()
# Не больше 100 МБ на диске: текущий файл до 10 МБ + 9 предыдущих (каждый ≤ 10 МБ,
# после сжатия обычно в разы меньше). Старее 9 архивов удаляются при ротации.
logger.add(
    sink='discord_bot.log',
    level=10,
    rotation='10 MB',
    retention=9,
    compression='gz',
    mode='a',
)

intents = discord.Intents.all()

bot = discord.Bot(intents=intents)
if settings.debug_server_id:
    bot = discord.Bot(intents=intents, debug_guilds=[settings.debug_server_id])


@bot.event
async def on_ready() -> None:
    """Событие запуска бота"""

    await async_orm.create_tables()
    try:
        # РЧД, начатая до перехода на RcdParticipant, хранит список только в сообщении
        await import_legacy_rcd_list(bot)
    except Exception as error:
        logger.error(f'Не удалось перенести список РЧД из сообщения в БД: "{error}"')
    await restore_active_auctions(bot)
    app_channel = await bot.fetch_channel(APPLICATION_CHANNEL_ID)
    if not isinstance(app_channel, TextChannel):
        logger.error(
            f'Канал APPLICATION_CHANNEL_ID={APPLICATION_CHANNEL_ID} '
            f'не является TextChannel'
        )
        return
    bot.add_view(RandomButton())
    bot.add_view(RenameButton(channel=app_channel))
    bot.add_view(ApplicationButton(channel=app_channel))
    bot.add_view(AccessDeniedView())
    bot.add_view(SetGroupButton())
    bot.add_view(EditGroupButton())
    bot.add_view(StartRCDButton())
    bot.add_view(RCDButton())
    bot.add_view(PrivateMessageView())
    create_rcd_list_view = CreateRCDList()
    for index, role in INDEX_CLASS_ROLE.items():
        create_rcd_list_view.add_item(AddMemberToListButton(
            label=f'Редактировать "{role[:-2]}ов"',
            custom_id=f'{index}КнопкаДобавления'
        ))
    bot.add_view(create_rcd_list_view)
    cstm_btn_ids = await role_app_orm.get_btn_cstm_ids()
    for id in cstm_btn_ids:
        acc_btn_cstm_id, den_btn_cstm_id = id
        bot.add_view(RoleButton(acc_btn_cstm_id, den_btn_cstm_id))
    # bot.add_view(discord.ui.View(PveAppButton(), timeout=None))
    # create_list_view = discord.ui.View(timeout=None)
    # create_list_view.add_item(PublishListButton())
    # create_list_view.add_item(NotificationButton())
    # create_list_view.add_item(StopAppButton())
    # for index, role in INDEX_CLASS_ROLE.items():
    #     create_list_view.add_item(AddMemberToListButtonPve(
    #         label=f'Редактировать "{role[:-2]}ов"',
    #         custom_id=f'{index}КнопкаДобавления'
    #     ))
    # bot.add_view(view=create_list_view)
    logger.info('Бот запущен и готов к работе!')


@bot.command()
async def reload_extentions(ctx: discord.ApplicationContext):
    """
    Команда для перезагрузки расширений.

    Parameters
    ----------
        ctx: discord.ApplicationContext
            Контекст команды.

    Returns
    -------
        None
    """
    if not has_required_role(ctx.user):
        return await ctx.respond(
            ANSWERS_IF_NO_ROLE,
            ephemeral=True,
            delete_after=15
        )
    bot.reload_extension('regular_commands.regular_commands')
    bot.reload_extension('rename_request.rename_request')
    bot.reload_extension('embed_manager.embed_manager')
    bot.reload_extension('randomaizer.randomaizer')
    bot.reload_extension('reminder.reminder')
    bot.reload_extension('rcd_aplication.rcd_aplication')
    bot.reload_extension('auction.auc_buttons')
    bot.reload_extension('role_application.role_application')
    bot.reload_extension('set_group.set_group')
    bot.reload_extension('pve_application.pve_application')
    await ctx.respond(
        '_Расширения перезагружены!_',
        ephemeral=True,
        delete_after=10
    )
    logger.info('Расширения перезагружены')


bot.load_extension('regular_commands.regular_commands')
bot.load_extension('rename_request.rename_request')
bot.load_extension('build_embeds.embed_manager')
bot.load_extension('rcd_aplication.rcd_aplication')
bot.load_extension('reminder.reminder')
bot.load_extension('randomaizer.randomaizer')
bot.load_extension('auction.auc_buttons')
bot.load_extension('role_application.role_application')
bot.load_extension('set_group.set_group')
bot.load_extension('pve_application.pve_application')
logger.info('Приложения запущены')


if __name__ == '__main__':
    bot.run(settings.token)
