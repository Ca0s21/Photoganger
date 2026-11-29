"""
Photoganger — Buscador de Fotos Duplicadas
============================================
Interfaz moderna (sidebar + tarjetas), selección inteligente de qué
conservar, vista previa en grande, borrado seguro a la papelera de
reciclaje, y soporte para 7 idiomas.

Instalación de dependencias:
    pip install pillow numpy pillow-heif ttkbootstrap send2trash

Ejecutar:
    python photoganger.py

Archivos requeridos en la misma carpeta:
    photoganger_icon.ico   (ícono de la ventana / barra de tareas)
    photoganger_icon.png   (ícono mostrado dentro del panel lateral)
"""

import os
import sys
import csv
import queue
import shutil
import hashlib
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

try:
    import ttkbootstrap as tb
    from ttkbootstrap.constants import *
except ImportError:
    print("Falta ttkbootstrap. Instala con: pip install ttkbootstrap")
    sys.exit(1)

try:
    from ttkbootstrap.tooltip import ToolTip      # ttkbootstrap 1.x / 2.0-2.2.x
except ImportError:
    from ttkbootstrap import ToolTip              # versiones más nuevas

try:
    import numpy as np
    from PIL import Image, ImageTk, ImageOps
except ImportError:
    print("Falta Pillow. Instala con: pip install pillow numpy pillow-heif")
    sys.exit(1)

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass  # Soporte HEIC/HEIF opcional

try:
    from send2trash import send2trash
    HAS_TRASH = True
except ImportError:
    HAS_TRASH = False  # Si no está instalado, se hará borrado permanente con aviso

SUPPORTED_EXT = {'.jpg', '.jpeg', '.jpe', '.jfif', '.png', '.bmp', '.gif', '.tiff', '.tif',
                 '.webp', '.avif', '.heic', '.heif'}
THUMB_SIZE = (140, 140)
PREVIEW_SIZE = (560, 560)
# Sensibilidad 1-10 -> distancia máxima permitida entre dos fotos (0-64, promedio de dos hashes)
THRESHOLD_BY_LEVEL = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 8, 8: 10, 9: 12, 10: 15}
DEFAULT_LEVEL = 6
THEMES = ["flatly", "cosmo", "litera", "minty", "darkly", "superhero", "cyborg"]

APP_NAME = "Photoganger"

LANG_NAMES = {
    'es': 'Español', 'en': 'English', 'de': 'Deutsch', 'ja': '日本語',
    'zh': '中文', 'fr': 'Français', 'ru': 'Русский'
}

T = {
    'es': dict(app_title="Buscador de Fotos Duplicadas", sidebar_lang="Idioma", sidebar_theme="Tema",
               sidebar_folder="Carpeta", btn_select_folder="Seleccionar carpeta", no_folder="Ninguna carpeta seleccionada",
               btn_scan="Buscar duplicados", btn_scanning="Analizando...", status_ready="Selecciona una carpeta para comenzar.",
               status_analyzing="Analizando {current}/{total} imágenes...", status_none="No se encontraron duplicados. ✅",
               status_found="{groups} grupos · {dupes} duplicadas · {space} para liberar",
               stat_photos="Fotos analizadas", skipped_info="⚠ {count} imágenes no se pudieron leer (ver)", skipped_title="Imágenes que no se pudieron leer", stat_groups="Grupos", stat_space="Espacio recuperable",
               group_title="Grupo {n} · {count} fotos", tag_exact="Idénticas", tag_similar="Similares",
               btn_recommended="Selección inteligente", btn_none="Deseleccionar todo", btn_delete="Eliminar seleccionadas",
               selected_info="{count} seleccionadas · {space} a liberar", keep_badge="✓ Se conserva",
               confirm_title="Confirmar eliminación", confirm_msg="¿Enviar {count} fotos a la papelera de reciclaje?\nPodrás recuperarlas desde ahí.",
               confirm_msg_permanent="¿Eliminar PERMANENTEMENTE {count} fotos? (no se encontró send2trash, no se puede usar la papelera)\nEsta acción NO se puede deshacer.",
               deleted_msg="Se eliminaron {count} fotos.", nothing_title="Nada seleccionado", nothing_msg="No has marcado ninguna foto para eliminar.",
               errors_title="Errores", preview_title="Vista previa", no_dupes_scan="Aún no hay resultados. Selecciona una carpeta y busca duplicados.",
               search_placeholder="Buscar por nombre...", btn_move="Mover seleccionadas", btn_export="Exportar reporte",
               ctx_rename="Renombrar", ctx_open_location="Abrir ubicación", ctx_delete_this="Eliminar esta foto",
               rename_title="Renombrar archivo", rename_prompt="Nuevo nombre (con extensión):",
               rename_exists="Ya existe un archivo con ese nombre en esa carpeta.", rename_error="No se pudo renombrar: {error}",
               move_done="Se movieron {count} archivos.", export_done="Reporte exportado a:\n{path}",
               lbl_threshold="Sensibilidad de similitud",),

    'en': dict(app_title="Duplicate Photo Finder", sidebar_lang="Language", sidebar_theme="Theme",
               sidebar_folder="Folder", btn_select_folder="Select folder", no_folder="No folder selected",
               btn_scan="Find duplicates", btn_scanning="Scanning...", status_ready="Select a folder to begin.",
               status_analyzing="Scanning {current}/{total} images...", status_none="No duplicates found. ✅",
               status_found="{groups} groups · {dupes} duplicates · {space} to free up",
               stat_photos="Photos scanned", skipped_info="⚠ {count} images could not be read (view)", skipped_title="Images that could not be read", stat_groups="Groups", stat_space="Recoverable space",
               group_title="Group {n} · {count} photos", tag_exact="Identical", tag_similar="Similar",
               btn_recommended="Smart select", btn_none="Deselect all", btn_delete="Delete selected",
               selected_info="{count} selected · {space} to free", keep_badge="✓ Keep",
               confirm_title="Confirm deletion", confirm_msg="Send {count} photos to the recycle bin?\nYou can restore them from there.",
               confirm_msg_permanent="PERMANENTLY delete {count} photos? (send2trash not found, recycle bin unavailable)\nThis CANNOT be undone.",
               deleted_msg="{count} photos deleted.", nothing_title="Nothing selected", nothing_msg="You haven't marked any photo for deletion.",
               errors_title="Errors", preview_title="Preview", no_dupes_scan="No results yet. Select a folder and scan for duplicates.",
               search_placeholder="Search by name...", btn_move="Move selected", btn_export="Export report",
               ctx_rename="Rename", ctx_open_location="Open location", ctx_delete_this="Delete this photo",
               rename_title="Rename file", rename_prompt="New name (with extension):",
               rename_exists="A file with that name already exists in that folder.", rename_error="Could not rename: {error}",
               move_done="{count} files moved.", export_done="Report exported to:\n{path}",
               lbl_threshold="Similarity sensitivity",),

    'de': dict(app_title="Duplikat-Fotofinder", sidebar_lang="Sprache", sidebar_theme="Design",
               sidebar_folder="Ordner", btn_select_folder="Ordner wählen", no_folder="Kein Ordner ausgewählt",
               btn_scan="Duplikate suchen", btn_scanning="Analysiere...", status_ready="Wähle einen Ordner, um zu beginnen.",
               status_analyzing="Analysiere {current}/{total} Bilder...", status_none="Keine Duplikate gefunden. ✅",
               status_found="{groups} Gruppen · {dupes} Duplikate · {space} freigebbar",
               stat_photos="Analysierte Fotos", skipped_info="⚠ {count} Bilder konnten nicht gelesen werden (anzeigen)", skipped_title="Nicht lesbare Bilder", stat_groups="Gruppen", stat_space="Freigebbarer Speicher",
               group_title="Gruppe {n} · {count} Fotos", tag_exact="Identisch", tag_similar="Ähnlich",
               btn_recommended="Intelligente Auswahl", btn_none="Auswahl aufheben", btn_delete="Ausgewählte löschen",
               selected_info="{count} ausgewählt · {space} freizugeben", keep_badge="✓ Behalten",
               confirm_title="Löschen bestätigen", confirm_msg="{count} Fotos in den Papierkorb verschieben?\nDu kannst sie von dort wiederherstellen.",
               confirm_msg_permanent="{count} Fotos ENDGÜLTIG löschen? (send2trash fehlt, Papierkorb nicht verfügbar)\nDies kann NICHT rückgängig gemacht werden.",
               deleted_msg="{count} Fotos gelöscht.", nothing_title="Nichts ausgewählt", nothing_msg="Du hast kein Foto zum Löschen markiert.",
               errors_title="Fehler", preview_title="Vorschau", no_dupes_scan="Noch keine Ergebnisse. Wähle einen Ordner und suche nach Duplikaten.",
               search_placeholder="Nach Namen suchen...", btn_move="Ausgewählte verschieben", btn_export="Bericht exportieren",
               ctx_rename="Umbenennen", ctx_open_location="Speicherort öffnen", ctx_delete_this="Dieses Foto löschen",
               rename_title="Datei umbenennen", rename_prompt="Neuer Name (mit Erweiterung):",
               rename_exists="In diesem Ordner existiert bereits eine Datei mit diesem Namen.", rename_error="Umbenennen fehlgeschlagen: {error}",
               move_done="{count} Dateien verschoben.", export_done="Bericht exportiert nach:\n{path}",
               lbl_threshold="Ähnlichkeitsempfindlichkeit",),

    'ja': dict(app_title="重複写真ファインダー", sidebar_lang="言語", sidebar_theme="テーマ",
               sidebar_folder="フォルダ", btn_select_folder="フォルダを選択", no_folder="フォルダが選択されていません",
               btn_scan="重複を検索", btn_scanning="解析中...", status_ready="フォルダを選択して開始してください。",
               status_analyzing="{current}/{total} 枚を解析中...", status_none="重複は見つかりませんでした。✅",
               status_found="{groups} グループ · {dupes} 件の重複 · {space} 節約可能",
               stat_photos="解析した写真", skipped_info="⚠ {count} 枚の画像を読み込めませんでした（表示）", skipped_title="読み込めなかった画像", stat_groups="グループ", stat_space="回収可能な容量",
               group_title="グループ {n} · {count} 枚", tag_exact="完全一致", tag_similar="類似",
               btn_recommended="スマート選択", btn_none="選択解除", btn_delete="選択項目を削除",
               selected_info="{count} 件選択 · {space} 節約可能", keep_badge="✓ 保持",
               confirm_title="削除の確認", confirm_msg="{count} 枚の写真をごみ箱に移動しますか？\nそこから復元できます。",
               confirm_msg_permanent="{count} 枚を完全に削除しますか？（send2trashが見つからずごみ箱を使用できません）\nこの操作は元に戻せません。",
               deleted_msg="{count} 枚の写真を削除しました。", nothing_title="未選択", nothing_msg="削除する写真が選択されていません。",
               errors_title="エラー", preview_title="プレビュー", no_dupes_scan="まだ結果がありません。フォルダを選択して重複を検索してください。",
               search_placeholder="名前で検索...", btn_move="選択項目を移動", btn_export="レポートを出力",
               ctx_rename="名前を変更", ctx_open_location="保存場所を開く", ctx_delete_this="この写真を削除",
               rename_title="ファイル名を変更", rename_prompt="新しい名前（拡張子込み）:",
               rename_exists="そのフォルダに同じ名前のファイルが既に存在します。", rename_error="名前を変更できませんでした: {error}",
               move_done="{count} 個のファイルを移動しました。", export_done="レポートを出力しました:\n{path}",
               lbl_threshold="類似度の感度",),

    'zh': dict(app_title="重复照片查找器", sidebar_lang="语言", sidebar_theme="主题",
               sidebar_folder="文件夹", btn_select_folder="选择文件夹", no_folder="未选择文件夹",
               btn_scan="查找重复项", btn_scanning="正在分析...", status_ready="请选择一个文件夹开始。",
               status_analyzing="正在分析 {current}/{total} 张图片...", status_none="未发现重复照片。✅",
               status_found="{groups} 个分组 · {dupes} 张重复 · 可释放 {space}",
               stat_photos="已分析照片", skipped_info="⚠ 有 {count} 张图片无法读取（查看）", skipped_title="无法读取的图片", stat_groups="分组数", stat_space="可释放空间",
               group_title="分组 {n} · {count} 张照片", tag_exact="完全相同", tag_similar="相似",
               btn_recommended="智能选择", btn_none="取消全选", btn_delete="删除所选",
               selected_info="已选 {count} 张 · 可释放 {space}", keep_badge="✓ 保留",
               confirm_title="确认删除", confirm_msg="将 {count} 张照片移到回收站吗？\n之后可以从回收站恢复。",
               confirm_msg_permanent="要永久删除 {count} 张照片吗？（未找到 send2trash，无法使用回收站）\n此操作无法撤销。",
               deleted_msg="已删除 {count} 张照片。", nothing_title="未选择任何内容", nothing_msg="你还没有标记要删除的照片。",
               errors_title="错误", preview_title="预览", no_dupes_scan="暂无结果。请选择文件夹并搜索重复项。",
               search_placeholder="按名称搜索...", btn_move="移动所选", btn_export="导出报告",
               ctx_rename="重命名", ctx_open_location="打开所在位置", ctx_delete_this="删除这张照片",
               rename_title="重命名文件", rename_prompt="新名称（含扩展名）：",
               rename_exists="该文件夹中已存在同名文件。", rename_error="无法重命名：{error}",
               move_done="已移动 {count} 个文件。", export_done="报告已导出至：\n{path}",
               lbl_threshold="相似度灵敏度",),

    'fr': dict(app_title="Détecteur de photos en double", sidebar_lang="Langue", sidebar_theme="Thème",
               sidebar_folder="Dossier", btn_select_folder="Choisir un dossier", no_folder="Aucun dossier sélectionné",
               btn_scan="Rechercher les doublons", btn_scanning="Analyse...", status_ready="Sélectionnez un dossier pour commencer.",
               status_analyzing="Analyse de {current}/{total} images...", status_none="Aucun doublon trouvé. ✅",
               status_found="{groups} groupes · {dupes} doublons · {space} à libérer",
               stat_photos="Photos analysées", skipped_info="⚠ {count} images illisibles (voir)", skipped_title="Images illisibles", stat_groups="Groupes", stat_space="Espace récupérable",
               group_title="Groupe {n} · {count} photos", tag_exact="Identiques", tag_similar="Similaires",
               btn_recommended="Sélection intelligente", btn_none="Tout désélectionner", btn_delete="Supprimer la sélection",
               selected_info="{count} sélectionnées · {space} à libérer", keep_badge="✓ Conservée",
               confirm_title="Confirmer la suppression", confirm_msg="Envoyer {count} photos à la corbeille ?\nVous pourrez les restaurer depuis là-bas.",
               confirm_msg_permanent="Supprimer DÉFINITIVEMENT {count} photos ? (send2trash introuvable, corbeille indisponible)\nAction IRRÉVERSIBLE.",
               deleted_msg="{count} photos supprimées.", nothing_title="Rien de sélectionné", nothing_msg="Vous n'avez marqué aucune photo à supprimer.",
               errors_title="Erreurs", preview_title="Aperçu", no_dupes_scan="Pas encore de résultats. Sélectionnez un dossier et lancez la recherche.",
               search_placeholder="Rechercher par nom...", btn_move="Déplacer la sélection", btn_export="Exporter le rapport",
               ctx_rename="Renommer", ctx_open_location="Ouvrir l'emplacement", ctx_delete_this="Supprimer cette photo",
               rename_title="Renommer le fichier", rename_prompt="Nouveau nom (avec extension) :",
               rename_exists="Un fichier avec ce nom existe déjà dans ce dossier.", rename_error="Impossible de renommer : {error}",
               move_done="{count} fichiers déplacés.", export_done="Rapport exporté vers :\n{path}",
               lbl_threshold="Sensibilité de similarité",),

    'ru': dict(app_title="Поиск дублей фотографий", sidebar_lang="Язык", sidebar_theme="Тема",
               sidebar_folder="Папка", btn_select_folder="Выбрать папку", no_folder="Папка не выбрана",
               btn_scan="Найти дубликаты", btn_scanning="Анализ...", status_ready="Выберите папку, чтобы начать.",
               status_analyzing="Анализ {current}/{total} изображений...", status_none="Дубликаты не найдены. ✅",
               status_found="{groups} групп · {dupes} дубликатов · {space} можно освободить",
               stat_photos="Проанализировано фото", skipped_info="⚠ Не удалось прочитать изображений: {count} (показать)", skipped_title="Нечитаемые изображения", stat_groups="Группы", stat_space="Можно освободить",
               group_title="Группа {n} · {count} фото", tag_exact="Идентичные", tag_similar="Похожие",
               btn_recommended="Умный выбор", btn_none="Снять выделение", btn_delete="Удалить выбранное",
               selected_info="Выбрано {count} · освободится {space}", keep_badge="✓ Оставить",
               confirm_title="Подтвердите удаление", confirm_msg="Отправить {count} фото в корзину?\nВы сможете восстановить их оттуда.",
               confirm_msg_permanent="Удалить {count} фото НАВСЕГДА? (send2trash не найден, корзина недоступна)\nЭто действие нельзя отменить.",
               deleted_msg="Удалено фото: {count}.", nothing_title="Ничего не выбрано", nothing_msg="Вы не отметили ни одной фотографии для удаления.",
               errors_title="Ошибки", preview_title="Просмотр", no_dupes_scan="Результатов пока нет. Выберите папку и запустите поиск дубликатов.",
               search_placeholder="Поиск по имени...", btn_move="Переместить выбранное", btn_export="Экспортировать отчёт",
               ctx_rename="Переименовать", ctx_open_location="Открыть расположение", ctx_delete_this="Удалить это фото",
               rename_title="Переименовать файл", rename_prompt="Новое имя (с расширением):",
               rename_exists="Файл с таким именем уже существует в этой папке.", rename_error="Не удалось переименовать: {error}",
               move_done="Перемещено файлов: {count}.", export_done="Отчёт экспортирован в:\n{path}",
               lbl_threshold="Чувствительность сходства",),
}


# ----------------------------------------------------------------------
#  Textos añadidos en la versión 1.1 (se fusionan con T)
# ----------------------------------------------------------------------
T_EXTRA = {
    'es': dict(
        sens_strict="Estricta", sens_balanced="Equilibrada", sens_flexible="Flexible", sens_value="{n} / 10 · {name}",
        sens_tooltip="Elige qué tan parecidas deben ser dos fotos para agruparlas (de 1 a 10).\n\n"
                     "• 1-3 · Estricta: solo fotos casi idénticas (el mismo archivo recomprimido, reducido o en otro formato). "
                     "Casi no hay falsos positivos, pero pasa por alto fotos editadas o recortadas.\n\n"
                     "• 4-7 · Equilibrada (recomendado: 5-7): detecta copias, versiones reducidas, con otro brillo, giradas o en espejo.\n\n"
                     "• 8-10 · Flexible: también agrupa fotos retocadas o recortadas, pero puede juntar fotos distintas que se "
                     "parecen (misma escena, fondo o colores).\n\n"
                     "Después de buscar, mueve la barra y los grupos se actualizan al instante. Revisa siempre antes de borrar.",
        btn_cancel="Cancelar", status_cancelled="Búsqueda cancelada.", scan_error="Ocurrió un error durante el análisis:\n{error}",
        btn_more="Mostrar más grupos ({count} restantes)", warning_title="Atención",
        warn_all_selected="Marcaste TODAS las fotos de {count} grupo(s). Deja al menos una sin marcar en cada grupo para no perder la foto.",
        trash_failed_ask="No se pudieron enviar {count} archivo(s) a la papelera (por ejemplo, en discos externos o de red).\n¿Eliminarlos de forma permanente? Esta acción no se puede deshacer.",
        rename_invalid="El nombre no puede estar vacío ni contener estos caracteres: \\ / : * ? \" < > |"),

    'en': dict(
        sens_strict="Strict", sens_balanced="Balanced", sens_flexible="Flexible", sens_value="{n} / 10 · {name}",
        sens_tooltip="Choose how alike two photos must be to be grouped (1 to 10).\n\n"
                     "• 1-3 · Strict: only near-identical photos (the same file recompressed, resized or in another format). "
                     "Almost no false positives, but it misses edited or cropped photos.\n\n"
                     "• 4-7 · Balanced (recommended: 5-7): finds copies, resized versions, brightness changes, rotated or mirrored photos.\n\n"
                     "• 8-10 · Flexible: also groups retouched or cropped photos, but may group different photos that look alike "
                     "(same scene, background or colors).\n\n"
                     "After scanning, move the slider and the groups update instantly. Always review before deleting.",
        btn_cancel="Cancel", status_cancelled="Scan cancelled.", scan_error="An error occurred during the scan:\n{error}",
        btn_more="Show more groups ({count} remaining)", warning_title="Warning",
        warn_all_selected="You marked ALL photos in {count} group(s). Leave at least one unmarked in each group so you don't lose the photo.",
        trash_failed_ask="{count} file(s) could not be sent to the recycle bin (for example on external or network drives).\nDelete them permanently? This cannot be undone.",
        rename_invalid="The name cannot be empty or contain these characters: \\ / : * ? \" < > |"),

    'de': dict(
        sens_strict="Streng", sens_balanced="Ausgewogen", sens_flexible="Flexibel", sens_value="{n} / 10 · {name}",
        sens_tooltip="Legt fest, wie ähnlich zwei Fotos sein müssen, um gruppiert zu werden (1 bis 10).\n\n"
                     "• 1-3 · Streng: nur nahezu identische Fotos (dieselbe Datei neu komprimiert, verkleinert oder in anderem Format). "
                     "Kaum Fehlalarme, übersieht aber bearbeitete oder zugeschnittene Fotos.\n\n"
                     "• 4-7 · Ausgewogen (empfohlen: 5-7): erkennt Kopien, verkleinerte Versionen, Helligkeitsänderungen, gedrehte oder gespiegelte Fotos.\n\n"
                     "• 8-10 · Flexibel: gruppiert auch retuschierte oder zugeschnittene Fotos, kann aber verschiedene, ähnlich aussehende "
                     "Fotos zusammenfassen (gleiche Szene, Hintergrund oder Farben).\n\n"
                     "Nach der Suche aktualisieren sich die Gruppen sofort, wenn du den Regler bewegst. Prüfe immer vor dem Löschen.",
        btn_cancel="Abbrechen", status_cancelled="Suche abgebrochen.", scan_error="Bei der Analyse ist ein Fehler aufgetreten:\n{error}",
        btn_more="Weitere Gruppen anzeigen ({count} übrig)", warning_title="Achtung",
        warn_all_selected="Du hast ALLE Fotos von {count} Gruppe(n) markiert. Lass in jeder Gruppe mindestens ein Foto unmarkiert, damit es nicht verloren geht.",
        trash_failed_ask="{count} Datei(en) konnten nicht in den Papierkorb verschoben werden (z. B. auf externen oder Netzlaufwerken).\nEndgültig löschen? Dies kann nicht rückgängig gemacht werden.",
        rename_invalid="Der Name darf nicht leer sein und keines dieser Zeichen enthalten: \\ / : * ? \" < > |"),

    'ja': dict(
        sens_strict="厳しい", sens_balanced="標準", sens_flexible="ゆるい", sens_value="{n} / 10 · {name}",
        sens_tooltip="2枚の写真がどれくらい似ていればグループにするかを選びます（1〜10）。\n\n"
                     "・1〜3 ｜厳しい：ほぼ同一の写真のみ（同じファイルの再圧縮・縮小・別形式）。誤検出はほとんどありませんが、"
                     "編集やトリミングされた写真は見逃します。\n\n"
                     "・4〜7 ｜標準（推奨：5〜7）：コピー、縮小版、明るさの違い、回転や左右反転した写真を検出します。\n\n"
                     "・8〜10 ｜ゆるい：修正やトリミングされた写真もまとめますが、似ているだけの別の写真（同じ場面・背景・色）も混ざることがあります。\n\n"
                     "検索後にスライダーを動かすと、グループがすぐに更新されます。削除する前に必ず確認してください。",
        btn_cancel="キャンセル", status_cancelled="検索をキャンセルしました。", scan_error="解析中にエラーが発生しました：\n{error}",
        btn_more="さらにグループを表示（残り {count}）", warning_title="注意",
        warn_all_selected="{count} グループで写真をすべて選択しています。写真を失わないよう、各グループで少なくとも1枚は選択を外してください。",
        trash_failed_ask="{count} 件のファイルをごみ箱に送れませんでした（外付けドライブやネットワークドライブなど）。\n完全に削除しますか？この操作は元に戻せません。",
        rename_invalid="名前を空にしたり、次の文字を含めたりすることはできません： \\ / : * ? \" < > |"),

    'zh': dict(
        sens_strict="严格", sens_balanced="均衡", sens_flexible="宽松", sens_value="{n} / 10 · {name}",
        sens_tooltip="选择两张照片要多相似才会被归为一组（1 到 10）。\n\n"
                     "• 1-3 · 严格：仅限几乎相同的照片（同一文件重新压缩、缩小或转换格式）。几乎没有误判，但会漏掉编辑或裁剪过的照片。\n\n"
                     "• 4-7 · 均衡（推荐 5-7）：可检测副本、缩小版本、亮度不同、旋转或镜像的照片。\n\n"
                     "• 8-10 · 宽松：也会归并修饰或裁剪过的照片，但可能把相似的不同照片（同一场景、背景或颜色）放在一起。\n\n"
                     "搜索完成后拖动滑块，分组会立即更新。删除前请务必检查。",
        btn_cancel="取消", status_cancelled="搜索已取消。", scan_error="分析时出错：\n{error}",
        btn_more="显示更多分组（还剩 {count} 个）", warning_title="注意",
        warn_all_selected="你选中了 {count} 个分组中的全部照片。请在每组中至少留一张不选，以免丢失照片。",
        trash_failed_ask="有 {count} 个文件无法移到回收站（例如在外接硬盘或网络驱动器上）。\n要永久删除吗？此操作无法撤销。",
        rename_invalid="名称不能为空，也不能包含这些字符： \\ / : * ? \" < > |"),

    'fr': dict(
        sens_strict="Stricte", sens_balanced="Équilibrée", sens_flexible="Souple", sens_value="{n} / 10 · {name}",
        sens_tooltip="Choisissez à quel point deux photos doivent se ressembler pour être regroupées (de 1 à 10).\n\n"
                     "• 1-3 · Stricte : uniquement les photos quasi identiques (même fichier recompressé, réduit ou dans un autre format). "
                     "Presque aucun faux positif, mais les photos retouchées ou recadrées passent à côté.\n\n"
                     "• 4-7 · Équilibrée (recommandé : 5-7) : détecte les copies, versions réduites, changements de luminosité, photos pivotées ou en miroir.\n\n"
                     "• 8-10 · Souple : regroupe aussi les photos retouchées ou recadrées, mais peut réunir des photos différentes qui se "
                     "ressemblent (même scène, arrière-plan ou couleurs).\n\n"
                     "Après la recherche, déplacez le curseur : les groupes se mettent à jour instantanément. Vérifiez toujours avant de supprimer.",
        btn_cancel="Annuler", status_cancelled="Recherche annulée.", scan_error="Une erreur s'est produite pendant l'analyse :\n{error}",
        btn_more="Afficher plus de groupes ({count} restants)", warning_title="Attention",
        warn_all_selected="Vous avez coché TOUTES les photos de {count} groupe(s). Laissez au moins une photo décochée dans chaque groupe pour ne pas la perdre.",
        trash_failed_ask="{count} fichier(s) n'ont pas pu être envoyés à la corbeille (par exemple sur des disques externes ou réseau).\nLes supprimer définitivement ? Cette action est irréversible.",
        rename_invalid="Le nom ne peut pas être vide ni contenir ces caractères : \\ / : * ? \" < > |"),

    'ru': dict(
        sens_strict="Строгая", sens_balanced="Сбалансированная", sens_flexible="Гибкая", sens_value="{n} / 10 · {name}",
        sens_tooltip="Выберите, насколько похожими должны быть две фотографии, чтобы попасть в одну группу (от 1 до 10).\n\n"
                     "• 1-3 · Строгая: только почти одинаковые фото (тот же файл, пересжатый, уменьшенный или в другом формате). "
                     "Ложных срабатываний почти нет, но отредактированные и обрезанные фото пропускаются.\n\n"
                     "• 4-7 · Сбалансированная (рекомендуется 5-7): находит копии, уменьшенные версии, изменения яркости, повёрнутые и зеркальные фото.\n\n"
                     "• 8-10 · Гибкая: объединяет и отретушированные или обрезанные фото, но может сгруппировать разные, но похожие снимки "
                     "(та же сцена, фон или цвета).\n\n"
                     "После поиска двигайте ползунок — группы обновляются мгновенно. Всегда проверяйте перед удалением.",
        btn_cancel="Отмена", status_cancelled="Поиск отменён.", scan_error="Во время анализа произошла ошибка:\n{error}",
        btn_more="Показать ещё группы (осталось {count})", warning_title="Внимание",
        warn_all_selected="Вы отметили ВСЕ фото в группах: {count}. Оставьте в каждой группе хотя бы одно фото неотмеченным, чтобы не потерять его.",
        trash_failed_ask="Не удалось отправить в корзину файлов: {count} (например, на внешних или сетевых дисках).\nУдалить их безвозвратно? Это действие нельзя отменить.",
        rename_invalid="Имя не может быть пустым или содержать символы: \\ / : * ? \" < > |"),
}
for _lang, _extra in T_EXTRA.items():
    T[_lang].update(_extra)



# ======================================================================
#  Motor de detección (independiente de la interfaz)
# ======================================================================
_N = 32
_DCT = 2 * np.cos(np.pi * np.arange(_N)[:, None] * (2 * np.arange(_N)[None, :] + 1) / (2 * _N))
_LANCZOS = Image.Resampling.LANCZOS
FLAT_STD = 8.0          # una imagen con desviación menor es casi lisa (sin detalle)
FLAT_MEAN_DIFF = 16.0   # a las casi lisas se les exige además un brillo medio parecido
INVALID_NAME_CHARS = set('\\/:*?"<>|')


def open_image_upright(path):
    """Abre una imagen aplicando la orientación EXIF (fotos de celular) y
    aplanando la transparencia sobre fondo blanco. Devuelve (imagen_RGB, (ancho, alto) reales)."""
    img = Image.open(path)
    size = img.size
    orientation = img.getexif().get(0x0112)
    if orientation in (5, 6, 7, 8):
        size = (size[1], size[0])
    try:
        img.draft('RGB', (1024, 1024))   # JPEG: decodifica más rápido a menor tamaño
    except Exception:
        pass
    img = ImageOps.exif_transpose(img)
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
        rgba = img.convert('RGBA')
        bg = Image.new('RGB', rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    else:
        img = img.convert('RGB')
    return img, size


def _orientations(img):
    """Las 8 versiones de la imagen (rotaciones de 90° y espejos)."""
    T_ = Image.Transpose
    return [img, img.transpose(T_.ROTATE_90), img.transpose(T_.ROTATE_180), img.transpose(T_.ROTATE_270),
            img.transpose(T_.FLIP_LEFT_RIGHT), img.transpose(T_.TRANSPOSE),
            img.transpose(T_.FLIP_TOP_BOTTOM), img.transpose(T_.TRANSVERSE)]


def _phash_bits(gray):
    """Hash perceptual (DCT) de 64 bits, implementado con numpy (sin scipy)."""
    px = np.asarray(gray.resize((_N, _N), _LANCZOS), dtype=np.float64)
    low = (_DCT @ px @ _DCT.T)[:8, :8]
    return (low > np.median(low)).ravel()


def _dhash_bits(gray):
    """Hash de gradiente de 64 bits."""
    px = np.asarray(gray.resize((9, 8), _LANCZOS), dtype=np.float64)
    return (px[:, 1:] > px[:, :-1]).ravel()


def file_md5(path, chunk_size=1 << 20):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class ScanData:
    """Resultado del análisis pesado (hashes de cada imagen). Se guarda para poder
    reagrupar al instante cuando el usuario cambia la sensibilidad, sin volver a leer fotos."""

    def __init__(self):
        self.paths, self.md5, self.dims, self.fsize = [], [], [], []
        self.P, self.D, self.mean, self.std = [], [], [], []
        self.index = {}          # ruta -> posición (solo las imágenes que siguen existiendo)
        self.skipped = []        # [(ruta, error)]

    def add(self, path, md5, dims, fsize, P, D, mean, std):
        self.index[path] = len(self.paths)
        self.paths.append(path)
        self.md5.append(md5)
        self.dims.append(dims)
        self.fsize.append(fsize)
        self.P.append(P)
        self.D.append(D)
        self.mean.append(mean)
        self.std.append(std)

    def rename(self, old, new):
        i = self.index.pop(old, None)
        if i is not None:
            self.paths[i] = new
            self.index[new] = i

    def remove(self, paths):
        for p in paths:
            self.index.pop(p, None)


def _extract(path):
    md5 = file_md5(path)
    fsize = os.path.getsize(path)
    img, dims = open_image_upright(path)
    img.thumbnail((256, 256))
    gray = img.convert('L')
    variants = _orientations(gray)
    P = np.array([_phash_bits(v) for v in variants])
    D = np.array([_dhash_bits(v) for v in variants])
    small = np.asarray(gray.resize((_N, _N), _LANCZOS), dtype=np.float64)
    return md5, dims, fsize, P, D, float(small.mean()), float(small.std())


def scan_images(files, progress=None, cancel=None):
    """Lee y analiza todas las imágenes (varias a la vez). Devuelve un ScanData,
    o None si el usuario canceló."""
    data = ScanData()

    def work(path):
        if cancel is not None and cancel.is_set():
            return path, None, 'cancelado'
        try:
            return path, _extract(path), None
        except Exception as e:
            return path, None, f"{type(e).__name__}: {e}"

    workers = max(1, min(8, os.cpu_count() or 2))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (path, res, err) in enumerate(ex.map(work, files)):
            if cancel is not None and cancel.is_set():
                break
            if err:
                data.skipped.append((path, err))
            else:
                data.add(path, *res)
            if progress:
                progress(i + 1, len(files))
    if cancel is not None and cancel.is_set():
        return None
    return data


def cluster(data, threshold):
    """Agrupa duplicados exactos y visualmente similares.

    - Exactos: mismo MD5 (se tratan como una sola imagen).
    - Similares: promedio de la distancia de Hamming de phash y dhash (0-64) <= threshold,
      probando también las 8 rotaciones/espejos. Las imágenes casi lisas (sin detalle) se comparan
      solo por brillo medio, para no confundir, por ejemplo, una foto negra con una blanca.
    - Para evitar cadenas (A~B, B~C pero A distinta de C), cada grupo se forma alrededor de
      una imagen de referencia (la de mejor calidad) y solo entran las que se parecen a ELLA.

    Devuelve (grupos, tipos). Cada grupo es una lista de rutas; la primera es la de mayor calidad.
    """
    alive = sorted(data.index.values())
    if len(alive) < 2:
        return [], []

    by_md5 = {}
    for i in alive:
        by_md5.setdefault(data.md5[i], []).append(i)
    nodes = list(by_md5.values())
    nodes.sort(key=lambda nd: (data.dims[nd[0]][0] * data.dims[nd[0]][1], data.fsize[nd[0]]), reverse=True)

    rep = [nd[0] for nd in nodes]
    P = np.stack([data.P[i] for i in rep])             # (m, 8, 64)
    D = np.stack([data.D[i] for i in rep])
    M = np.array([data.mean[i] for i in rep])
    S = np.array([data.std[i] for i in rep])

    m = len(nodes)
    free = np.ones(m, dtype=bool)
    groups, gtypes = [], []
    for a in range(m):
        if not free[a]:
            continue
        free[a] = False
        members = [a]
        cand = np.nonzero(free)[0]
        if cand.size:
            dp = (P[cand] != P[a, 0]).sum(axis=2)       # (c, 8)
            dd = (D[cand] != D[a, 0]).sum(axis=2)
            score = ((dp + dd) / 2.0).min(axis=1)
            # Imágenes casi lisas: el hash no sirve (solo hay ruido), así que se decide por brillo medio.
            # Una lisa nunca se agrupa con una que tiene detalle.
            flat_a = S[a] < FLAT_STD
            flat_c = S[cand] < FLAT_STD
            mean_close = np.abs(M[cand] - M[a]) < FLAT_MEAN_DIFF
            ok = np.where(flat_a & flat_c, mean_close, np.where(flat_a | flat_c, False, score <= threshold))
            hit = cand[ok]
            free[hit] = False
            members += hit.tolist()
        idxs = [i for nd in members for i in nodes[nd]]
        if len(idxs) > 1:
            groups.append([data.paths[i] for i in idxs])
            gtypes.append('similar' if len(members) > 1 else 'exact')

    def savings(g):
        return sum(data.fsize[data.index[p]] for p in g[1:] if p in data.index)

    order = sorted(range(len(groups)), key=lambda g: -savings(groups[g]))
    return [groups[g] for g in order], [gtypes[g] for g in order]


def resource_path(filename):
    """Devuelve la ruta correcta a un archivo de recursos (íconos, etc.)
    tanto si el programa corre como script normal como si está empaquetado
    con PyInstaller (--onefile)."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def human_size(num_bytes):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if num_bytes < 1024:
            return f"{num_bytes:.0f} {unit}" if unit == 'B' else f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def safe_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def unique_destination(folder, name):
    """Ruta libre dentro de `folder`; si ya existe ese nombre agrega ' (1)', ' (2)'... para no sobrescribir."""
    base, ext = os.path.splitext(name)
    candidate = os.path.join(folder, name)
    n = 1
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    return candidate


# ======================================================================
#  Interfaz
# ======================================================================
class DuplicateFinderApp:
    GROUPS_PER_PAGE = 30

    def __init__(self):
        self.lang = 'es'
        self.win = tb.Window(themename="flatly", title=APP_NAME, size=(1180, 760))
        self.win.minsize(950, 700)
        try:
            self.win.iconbitmap(resource_path('photoganger_icon.ico'))
        except Exception:
            pass  # si falta el .ico, sigue funcionando con el ícono por defecto

        self.folder = None
        self.data = None            # ScanData del último análisis
        self.groups = []            # lista de listas de rutas
        self.group_types = []       # 'exact' o 'similar' por grupo
        self.resolutions = {}       # ruta -> (ancho, alto)
        self.thumb_cache = {}       # ruta -> PhotoImage (o None si no se pudo leer)
        self.check_vars = {}        # ruta -> BooleanVar
        self.last_status = ('ready',)
        self.level = DEFAULT_LEVEL
        self.threshold = THRESHOLD_BY_LEVEL[self.level]
        self.skipped = []
        self.total_scanned = 0
        self.scanning = False
        self.has_results = False
        self.cancel_event = threading.Event()
        self.page_limit = self.GROUPS_PER_PAGE
        self._regroup_job = None
        self._search_job = None
        self._cols = 4
        self.item_width = 200          # ancho estimado de cada foto; se corrige midiéndolo
        self.ui_queue = queue.Queue()      # los hilos NO tocan Tkinter: dejan aquí lo que la ventana debe hacer
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', lambda *a: self.schedule_search())

        self._build_sidebar()
        self._build_content()
        self.refresh_texts()
        self.win.after(50, self._poll_queue)

    # ---------- Comunicación segura entre hilos y ventana ----------
    def post(self, fn):
        """Puede llamarse desde cualquier hilo: la función se ejecutará en el hilo de la ventana."""
        self.ui_queue.put(fn)

    def _poll_queue(self):
        try:
            while True:
                fn = self.ui_queue.get_nowait()
                try:
                    fn()
                except Exception as e:
                    try:
                        messagebox.showerror(self.t('errors_title'), str(e))
                    except Exception:
                        pass
        except queue.Empty:
            pass
        self.win.after(50, self._poll_queue)

    # ---------- UI construction ----------
    def _build_sidebar(self):
        self.sidebar = tb.Frame(self.win, bootstyle="dark", width=250)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)

        try:
            icon_img = Image.open(resource_path('photoganger_icon.png'))
            icon_img.thumbnail((48, 48))
            self.sidebar_icon = ImageTk.PhotoImage(icon_img)
            dark_bg = self.win.style.colors.dark
            tk.Label(self.sidebar, image=self.sidebar_icon, bg=dark_bg, bd=0, highlightthickness=0).pack(pady=(14, 0))
        except Exception:
            tb.Label(self.sidebar, text="📸", font=("Segoe UI", 24), bootstyle="inverse-dark").pack(pady=(14, 0))
        tb.Label(self.sidebar, text=APP_NAME, font=("Segoe UI", 15, "bold"), bootstyle="inverse-dark").pack(pady=(2, 0))
        self.lbl_app_name = tb.Label(self.sidebar, font=("Segoe UI", 9), bootstyle="inverse-dark", wraplength=210, justify='center')
        self.lbl_app_name.pack(pady=(0, 6))

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=3)

        # Idioma
        self.lbl_lang = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_lang.pack(anchor='w', padx=15, pady=(6, 2))
        self.lang_combo = tb.Combobox(self.sidebar, values=list(LANG_NAMES.values()), state='readonly')
        self.lang_combo.set(LANG_NAMES[self.lang])
        self.lang_combo.pack(fill='x', padx=15)
        self.lang_combo.bind('<<ComboboxSelected>>', self.on_lang_change)

        # Tema
        self.lbl_theme = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_theme.pack(anchor='w', padx=15, pady=(8, 2))
        self.theme_combo = tb.Combobox(self.sidebar, values=THEMES, state='readonly')
        self.theme_combo.set("flatly")
        self.theme_combo.pack(fill='x', padx=15)
        self.theme_combo.bind('<<ComboboxSelected>>', lambda e: self.win.style.theme_use(self.theme_combo.get()))

        # Sensibilidad de similitud (1 a 10)
        threshold_header = tb.Frame(self.sidebar, bootstyle="dark")
        threshold_header.pack(fill='x', padx=15, pady=(10, 0))
        self.lbl_threshold = tb.Label(threshold_header, bootstyle="inverse-dark")
        self.lbl_threshold.pack(side='left')
        self.lbl_threshold_info = tb.Label(threshold_header, text=" ⓘ", bootstyle="inverse-dark",
                                            font=("Segoe UI", 10, "bold"), cursor="question_arrow")
        self.lbl_threshold_info.pack(side='left')
        self.threshold_tooltip = ToolTip(self.lbl_threshold_info, text="", bootstyle="info-inverse", wraplength=320)
        self.lbl_sens_value = tb.Label(self.sidebar, bootstyle="inverse-dark", font=("Segoe UI", 11, "bold"))
        self.lbl_sens_value.pack(anchor='w', padx=15, pady=(2, 0))
        self.threshold_scale = tb.Scale(self.sidebar, from_=1, to=10, orient='horizontal', bootstyle="info")
        self.threshold_scale.set(self.level)
        self.threshold_scale.configure(command=self.on_sensitivity)
        self.threshold_scale.pack(fill='x', padx=15)
        ticks = tb.Frame(self.sidebar, bootstyle="dark")
        ticks.pack(fill='x', padx=22)
        for n in range(1, 11):
            ticks.columnconfigure(n - 1, weight=1, uniform="tick")
            tb.Label(ticks, text=str(n), bootstyle="inverse-dark", font=("Segoe UI", 8)).grid(row=0, column=n - 1)

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=8)

        # Carpeta
        self.lbl_folder_title = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_folder_title.pack(anchor='w', padx=15)
        self.btn_folder = tb.Button(self.sidebar, bootstyle="secondary", command=self.select_folder)
        self.btn_folder.pack(fill='x', padx=15, pady=(5, 5))
        self.lbl_folder_path = tb.Label(self.sidebar, bootstyle="inverse-dark", wraplength=210, font=("Segoe UI", 8))
        self.lbl_folder_path.pack(anchor='w', padx=15)

        self.btn_scan = tb.Button(self.sidebar, bootstyle="primary", command=self.on_scan_button, state='disabled')
        self.btn_scan.pack(fill='x', padx=15, pady=(10, 4))

        self.progress = tb.Progressbar(self.sidebar, bootstyle="info-striped", mode='determinate')
        self.progress.pack(fill='x', padx=15, pady=(2, 2))

        self.lbl_status = tb.Label(self.sidebar, bootstyle="inverse-dark", wraplength=210, font=("Segoe UI", 9))
        self.lbl_status.pack(anchor='w', padx=15, pady=(2, 6))

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=3)

        # Estadísticas (tres columnas para ocupar poca altura)
        stats = tb.Frame(self.sidebar, bootstyle="dark")
        stats.pack(fill='x', padx=8, pady=(6, 0))
        self.stat_photos = self._make_stat_col(stats, 0)
        self.stat_groups = self._make_stat_col(stats, 1)
        self.stat_space = self._make_stat_col(stats, 2)
        self.btn_skipped = tb.Button(self.sidebar, bootstyle="warning-link", command=self.show_skipped)

    def _make_stat_col(self, parent, column):
        parent.columnconfigure(column, weight=1, uniform="stat")
        col = tb.Frame(parent, bootstyle="dark")
        col.grid(row=0, column=column, sticky='n', padx=2)
        lbl_val = tb.Label(col, text="—", bootstyle="inverse-dark", font=("Segoe UI", 12, "bold"))
        lbl_val.pack()
        lbl_name = tb.Label(col, bootstyle="inverse-dark", font=("Segoe UI", 8), wraplength=72, justify='center')
        lbl_name.pack()
        return {'name': lbl_name, 'val': lbl_val}

    def _build_content(self):
        content = tb.Frame(self.win)
        content.pack(side='left', fill='both', expand=True)

        search_row = tb.Frame(content)
        search_row.pack(fill='x', padx=15, pady=(10, 0))
        caption = tb.Frame(search_row)
        caption.pack(fill='x')
        self.lbl_search = tb.Label(caption, font=("Segoe UI", 9), bootstyle="secondary")
        self.lbl_search.pack(side='left')
        self.lbl_selected_info = tb.Label(caption, font=("Segoe UI", 9, "bold"))
        self.lbl_selected_info.pack(side='right')
        self.search_entry = tb.Entry(search_row, textvariable=self.search_var)
        self.search_entry.pack(fill='x', pady=(2, 0))

        actions = tb.Frame(content)
        actions.pack(fill='x', padx=15, pady=10)
        self.btn_delete = tb.Button(actions, bootstyle="danger", command=self.delete_selected)
        self.btn_delete.pack(side='right')
        self.btn_recommended = tb.Button(actions, bootstyle="info-outline", command=self.select_recommended)
        self.btn_recommended.pack(side='left')
        self.btn_none = tb.Button(actions, bootstyle="secondary-outline", command=self.select_none)
        self.btn_none.pack(side='left', padx=8)
        self.btn_move = tb.Button(actions, bootstyle="warning-outline", command=self.move_selected)
        self.btn_move.pack(side='left', padx=8)
        self.btn_export = tb.Button(actions, bootstyle="secondary-outline", command=self.export_report)
        self.btn_export.pack(side='left', padx=8)

        canvas_frame = tb.Frame(content)
        canvas_frame.pack(fill='both', expand=True, padx=15, pady=(0, 10))

        self.canvas = tk.Canvas(canvas_frame, highlightthickness=0)
        scrollbar = tb.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview, bootstyle="round")
        self.scroll_frame = tb.Frame(self.canvas)

        self.scroll_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._canvas_window = self.canvas.create_window((0, 0), window=self.scroll_frame, anchor='nw')
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        self.show_empty_placeholder()

    def columns_that_fit(self):
        width = self.canvas.winfo_width()
        if width < 200:
            width = 900
        return max(1, (width - 70) // self.item_width)

    def _on_canvas_resize(self, event):
        self.canvas.itemconfigure(self._canvas_window, width=event.width)
        cols = self.columns_that_fit()
        if cols != self._cols:
            self._cols = cols
            if self.has_results and not self.scanning:
                self.schedule_search()      # redibuja con el nuevo número de columnas

    def show_empty_placeholder(self):
        """(Re)crea el mensaje de 'sin resultados aún'. Se recrea siempre en vez de
        reutilizar un widget guardado, porque display_results() borra todo el
        contenido de scroll_frame y una referencia vieja quedaría inválida."""
        for w in list(self.scroll_frame.winfo_children()):
            w.destroy()
        tb.Label(self.scroll_frame, text=self.t('no_dupes_scan'), font=("Segoe UI", 11),
                  bootstyle="secondary").pack(pady=40)

    # ---------- i18n ----------
    def t(self, key, **kwargs):
        text = T[self.lang].get(key, key)
        return text.format(**kwargs) if kwargs else text

    def on_lang_change(self, event=None):
        code = [c for c, n in LANG_NAMES.items() if n == self.lang_combo.get()][0]
        self.lang = code
        self.refresh_texts()

    def refresh_texts(self):
        self.lbl_app_name.config(text=self.t('app_title'))
        self.lbl_lang.config(text=self.t('sidebar_lang'))
        self.lbl_theme.config(text=self.t('sidebar_theme'))
        self.lbl_folder_title.config(text=self.t('sidebar_folder'))
        self.btn_folder.config(text=self.t('btn_select_folder'))
        self.lbl_folder_path.config(text=self.folder if self.folder else self.t('no_folder'))
        self.update_scan_button()
        self.stat_photos['name'].config(text=self.t('stat_photos'))
        self.stat_groups['name'].config(text=self.t('stat_groups'))
        self.stat_space['name'].config(text=self.t('stat_space'))
        self.btn_recommended.config(text=self.t('btn_recommended'))
        self.btn_none.config(text=self.t('btn_none'))
        self.btn_move.config(text=self.t('btn_move'))
        self.btn_export.config(text=self.t('btn_export'))
        self.btn_delete.config(text=self.t('btn_delete'))
        self.lbl_threshold.config(text=self.t('lbl_threshold'))
        self.update_sens_label()
        self.update_skipped_button()
        self.threshold_tooltip.text = self.t('sens_tooltip')
        self.lbl_search.config(text=self.t('search_placeholder'))
        self.refresh_status()
        self.update_selected_info()
        if self.scanning:
            return
        if self.has_results:
            self.display_results()
        else:
            self.show_empty_placeholder()

    def refresh_status(self):
        kind = self.last_status[0]
        if kind == 'ready':
            self.lbl_status.config(text=self.t('status_ready'))
        elif kind == 'analyzing':
            self.lbl_status.config(text=self.t('status_analyzing', current=self.last_status[1], total=self.last_status[2]))
        elif kind == 'none':
            self.lbl_status.config(text=self.t('status_none'))
        elif kind == 'cancelled':
            self.lbl_status.config(text=self.t('status_cancelled'))
        elif kind == 'found':
            self.lbl_status.config(text=self.t('status_found', groups=self.last_status[1], dupes=self.last_status[2], space=human_size(self.last_status[3])))

    # ---------- Sensibilidad ----------
    def update_sens_label(self):
        if self.level <= 3:
            name = self.t('sens_strict')
        elif self.level <= 7:
            name = self.t('sens_balanced')
        else:
            name = self.t('sens_flexible')
        self.lbl_sens_value.config(text=self.t('sens_value', n=self.level, name=name))

    def on_sensitivity(self, value):
        v = float(value)
        level = int(round(v))
        if abs(v - level) > 1e-6:          # ajusta la barra a números enteros
            self.threshold_scale.set(level)
            return
        if level == self.level:
            return
        self.level = level
        self.threshold = THRESHOLD_BY_LEVEL[level]
        self.update_sens_label()
        self.schedule_regroup()

    def schedule_regroup(self):
        if self._regroup_job:
            self.win.after_cancel(self._regroup_job)
        self._regroup_job = self.win.after(250, self.regroup)

    def regroup(self):
        """Reagrupa con la nueva sensibilidad sin volver a leer las fotos."""
        self._regroup_job = None
        if self.scanning or self.data is None:
            return
        threshold = self.threshold

        def worker():
            groups, gtypes = cluster(self.data, threshold)
            self.post(lambda: self._apply_regroup(groups, gtypes, threshold))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_regroup(self, groups, gtypes, threshold):
        if threshold != self.threshold or self.scanning:
            return                          # llegó tarde: ya se movió la barra otra vez
        keep = [(g, t) for g, t in zip(groups, gtypes) if len([p for p in g if p in self.data.index]) >= 2]
        self.groups = [g for g, _ in keep]
        self.group_types = [t for _, t in keep]
        self.check_vars = {}
        self.page_limit = self.GROUPS_PER_PAGE
        self.display_results()

    # ---------- Carpeta / análisis ----------
    def select_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.folder = os.path.normpath(path)
            self.lbl_folder_path.config(text=self.folder)
            self.update_scan_button()

    def update_scan_button(self):
        try:
            if self.scanning:
                self.btn_scan.config(text=self.t('btn_cancel'), state='normal', bootstyle="danger")
            else:
                self.btn_scan.config(text=self.t('btn_scan'), state='normal' if self.folder else 'disabled',
                                      bootstyle="primary")
        except tk.TclError:
            pass

    def on_scan_button(self):
        if self.scanning:
            self.cancel_event.set()
        else:
            self.start_scan()

    def start_scan(self):
        if not self.folder or self.scanning:
            return
        self.scanning = True
        self.has_results = False
        self.cancel_event.clear()
        self.groups, self.group_types, self.resolutions = [], [], {}
        self.data, self.skipped, self.total_scanned = None, [], 0
        self.check_vars, self.thumb_cache = {}, {}
        self.page_limit = self.GROUPS_PER_PAGE
        self.update_scan_button()
        self.update_stats()
        self.update_selected_info()
        self.show_empty_placeholder()
        threading.Thread(target=self.scan_folder, daemon=True).start()

    def scan_folder(self):
        try:
            files = []
            for root_dir, _, filenames in os.walk(self.folder):
                for fn in filenames:
                    if Path(fn).suffix.lower() in SUPPORTED_EXT:
                        files.append(os.path.normpath(os.path.join(root_dir, fn)))

            total = len(files)
            self.last_status = ('analyzing', 0, total)
            self.post(self.refresh_status)
            self.post(lambda: self.progress.config(maximum=max(total, 1), value=0))

            def on_progress(done, total_files):
                self.post(lambda v=done: self.progress.config(value=v))
                if done % 3 == 0 or done == total_files:
                    self.last_status = ('analyzing', done, total_files)
                    self.post(self.refresh_status)

            data = scan_images(files, on_progress, self.cancel_event)
            if data is None:
                self.post(self.scan_cancelled)
                return
            groups, gtypes = cluster(data, self.threshold)
            self.post(lambda: self.scan_done(data, groups, gtypes))
        except Exception as e:
            self.post(lambda err=e: self.scan_failed(err))

    def scan_done(self, data, groups, gtypes):
        self.data = data
        self.groups, self.group_types = groups, gtypes
        self.resolutions = {p: data.dims[i] for p, i in data.index.items()}
        self.skipped = data.skipped
        self.total_scanned = len(data.index)
        self.scanning = False
        self.has_results = True
        self.update_scan_button()
        self.display_results()

    def scan_cancelled(self):
        self.scanning = False
        self.last_status = ('cancelled',)
        self.progress.config(value=0)
        self.update_scan_button()
        self.refresh_status()
        self.show_empty_placeholder()

    def scan_failed(self, err):
        self.scanning = False
        self.last_status = ('ready',)
        self.update_scan_button()
        self.refresh_status()
        messagebox.showerror(self.t('errors_title'), self.t('scan_error', error=err))

    def show_skipped(self):
        top = tb.Toplevel(self.win)
        top.title(self.t('skipped_title'))
        top.geometry("720x360")
        txt = tk.Text(top, wrap='none')
        txt.pack(fill='both', expand=True, padx=8, pady=8)
        for path, err in self.skipped:
            txt.insert('end', f"{path}\n    -> {err}\n\n")
        txt.config(state='disabled')

    # ---------- Resultados ----------
    def schedule_search(self):
        if self._search_job:
            self.win.after_cancel(self._search_job)
        self._search_job = self.win.after(250, self._run_search)

    def _run_search(self):
        self._search_job = None
        self.page_limit = self.GROUPS_PER_PAGE
        if not self.scanning:
            self.display_results()

    def best_of(self, group):
        """La foto recomendada para conservar: mayor resolución, luego mayor peso;
        si empatan (copias idénticas) la más antigua y de nombre más corto (suele ser el original)."""
        def key(p):
            w, h = self.resolutions.get(p, (0, 0))
            try:
                st = os.stat(p)
                size, mtime = st.st_size, st.st_mtime
            except OSError:
                size, mtime = 0, 0
            return (w * h, size, -mtime, -len(os.path.basename(p)))
        return max(group, key=key)

    def get_var(self, path):
        var = self.check_vars.get(path)
        if var is None:
            var = tk.BooleanVar(value=False)
            var.trace_add('write', lambda *a: self.update_selected_info())
            self.check_vars[path] = var
        return var

    def get_thumb(self, path):
        if path not in self.thumb_cache:
            try:
                img, _ = open_image_upright(path)
                img.thumbnail(THUMB_SIZE)
                self.thumb_cache[path] = ImageTk.PhotoImage(img)
            except Exception:
                self.thumb_cache[path] = None
        return self.thumb_cache[path]

    def valid_groups(self):
        """[(número_de_grupo, rutas_existentes, tipo)] ignorando archivos que ya no existen."""
        out = []
        for gi, (group, gtype) in enumerate(zip(self.groups, self.group_types)):
            alive = [p for p in group if os.path.exists(p)]
            if len(alive) >= 2:
                out.append((gi, alive, gtype))
        return out

    def show_more(self):
        self.page_limit += self.GROUPS_PER_PAGE
        self.display_results()

    def display_results(self):
        if self.scanning:
            return
        for w in list(self.scroll_frame.winfo_children()):
            w.destroy()

        if not self.has_results:
            self.show_empty_placeholder()
            return

        valid = self.valid_groups()
        if not valid:
            self.last_status = ('none',)
            tb.Label(self.scroll_frame, text=self.t('status_none'), font=("Segoe UI", 12), bootstyle="success").pack(pady=40)
            self.refresh_status()
            self.update_stats()
            self.update_selected_info()
            return

        total_dupes = sum(len(g) - 1 for _, g, _ in valid)
        total_space = sum(sum(safe_size(p) for p in g) - safe_size(self.best_of(g)) for _, g, _ in valid)
        self.last_status = ('found', len(valid), total_dupes, total_space)
        self.refresh_status()
        self.update_stats(total_space)

        query = self.search_var.get().strip().lower()
        visible = [v for v in valid if not query or any(query in os.path.basename(p).lower() for p in v[1])]
        shown = visible[:self.page_limit]

        rendered_items = []
        for gi, group, gtype in shown:
            card = tb.Frame(self.scroll_frame, bootstyle="light", padding=10)
            card.pack(fill='x', pady=8)

            header = tb.Frame(card)
            header.pack(fill='x', anchor='w')
            tb.Label(header, text=self.t('group_title', n=gi + 1, count=len(group)), font=("Segoe UI", 11, "bold")).pack(side='left')
            tag_style = "success" if gtype == 'exact' else "warning"
            tag_text = self.t('tag_exact') if gtype == 'exact' else self.t('tag_similar')
            tb.Label(header, text=tag_text, bootstyle=f"{tag_style}-inverse", padding=(8, 2)).pack(side='left', padx=10)

            best = self.best_of(group)
            items_frame = tb.Frame(card)
            items_frame.pack(fill='x', pady=(8, 0))
            cols = self.columns_that_fit()
            self._cols = cols

            for n, path in enumerate(group):
                item = tb.Frame(items_frame, bootstyle="secondary", padding=6)
                item.grid(row=n // cols, column=n % cols, padx=6, pady=4, sticky='n')
                rendered_items.append(item)

                tkimg = self.get_thumb(path)
                if tkimg is not None:
                    img_lbl = tk.Label(item, image=tkimg, cursor="hand2")
                    img_lbl.pack()
                    img_lbl.bind("<Button-1>", lambda e, p=path: self.open_preview(p))
                    img_lbl.bind("<Button-3>", lambda e, p=path: self.show_context_menu(e, p))
                else:
                    tb.Label(item, text="?", width=15).pack()

                if path == best:
                    tb.Label(item, text=self.t('keep_badge'), bootstyle="success", font=("Segoe UI", 8, "bold")).pack()

                res = self.resolutions.get(path)
                res_txt = f"{res[0]}x{res[1]}" if res else ""
                name = os.path.basename(path)
                if len(name) > 24:
                    name = name[:11] + "…" + name[-12:]          # nombres largos no ensanchan la tarjeta
                name_lbl = tb.Checkbutton(item, text=f"{name}\n{res_txt} · {safe_size(path) / 1024:.0f} KB",
                                           variable=self.get_var(path), bootstyle="round-toggle")
                name_lbl.pack()
                name_lbl.bind("<Button-3>", lambda e, p=path: self.show_context_menu(e, p))

        # Mide el ancho real de las fotos; si no caben las columnas calculadas, redibuja con menos columnas
        self.win.update_idletasks()
        widest = max((w.winfo_reqwidth() for w in rendered_items), default=0) + 16
        if widest > self.item_width:
            self.item_width = min(widest, 400)
            self.display_results()
            return

        remaining = len(visible) - len(shown)
        if remaining > 0:
            tb.Button(self.scroll_frame, text=self.t('btn_more', count=remaining), bootstyle="secondary-outline",
                      command=self.show_more).pack(pady=12)

        self.update_selected_info()

    def show_context_menu(self, event, path):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label=self.t('ctx_rename'), command=lambda: self.rename_file(path))
        menu.add_command(label=self.t('ctx_open_location'), command=lambda: self.open_location(path))
        menu.add_separator()
        menu.add_command(label=self.t('ctx_delete_this'), command=lambda: self.delete_single(path))
        menu.tk_popup(event.x_root, event.y_root)

    # ---------- Quitar archivos del estado (sin volver a escanear) ----------
    def remove_from_state(self, paths):
        gone = set(paths)
        if not gone:
            return
        for p in gone:
            self.check_vars.pop(p, None)
            self.thumb_cache.pop(p, None)
            self.resolutions.pop(p, None)
        if self.data is not None:
            self.data.remove(gone)
            self.total_scanned = len(self.data.index)
        groups, gtypes = [], []
        for g, t in zip(self.groups, self.group_types):
            rest = [p for p in g if p not in gone]
            if len(rest) >= 2:
                groups.append(rest)
                gtypes.append(t)
        self.groups, self.group_types = groups, gtypes
        self.display_results()

    def send_to_trash(self, paths):
        """Envía a la papelera. Devuelve (eliminadas, fallidas[(ruta, error)]). Nunca borra en forma permanente
        por su cuenta si la papelera falla."""
        deleted, failed = [], []
        for orig in paths:
            path = os.path.normpath(orig)
            try:
                if HAS_TRASH:
                    send2trash(path)
                else:
                    os.remove(path)
                deleted.append(orig)
            except Exception as e:
                failed.append((orig, e))
        return deleted, failed

    def delete_paths(self, paths):
        """Borra `paths`; si la papelera falla, pregunta antes de borrar de forma permanente."""
        deleted, failed = self.send_to_trash(paths)
        if failed and HAS_TRASH:
            if messagebox.askyesno(self.t('warning_title'), self.t('trash_failed_ask', count=len(failed))):
                still = []
                for orig, _ in failed:
                    try:
                        os.remove(os.path.normpath(orig))
                        deleted.append(orig)
                    except Exception as e2:
                        still.append((orig, e2))
                failed = still
            else:
                failed = []
        self.remove_from_state(deleted)
        return deleted, failed

    # ---------- Renombrar / abrir ubicación / eliminar / mover / exportar ----------
    def rename_file(self, path):
        current_name = os.path.basename(path)
        new_name = simpledialog.askstring(self.t('rename_title'), self.t('rename_prompt'), initialvalue=current_name, parent=self.win)
        if new_name is None:
            return
        new_name = new_name.strip()
        if not new_name or any(c in INVALID_NAME_CHARS for c in new_name):
            messagebox.showerror(self.t('errors_title'), self.t('rename_invalid'))
            return
        if not os.path.splitext(new_name)[1]:
            new_name += os.path.splitext(current_name)[1]     # no perder la extensión
        if new_name == current_name:
            return
        new_path = os.path.normpath(os.path.join(os.path.dirname(path), new_name))
        same_file_other_case = os.path.normcase(new_path) == os.path.normcase(path)
        if os.path.exists(new_path) and not same_file_other_case:
            messagebox.showerror(self.t('errors_title'), self.t('rename_exists'))
            return
        try:
            os.rename(path, new_path)
        except Exception as e:
            messagebox.showerror(self.t('errors_title'), self.t('rename_error', error=e))
            return

        for group in self.groups:
            if path in group:
                group[group.index(path)] = new_path
        if path in self.check_vars:
            self.check_vars[new_path] = self.check_vars.pop(path)
        if path in self.resolutions:
            self.resolutions[new_path] = self.resolutions.pop(path)
        if path in self.thumb_cache:
            self.thumb_cache[new_path] = self.thumb_cache.pop(path)
        if self.data is not None:
            self.data.rename(path, new_path)
        self.display_results()

    def open_location(self, path):
        folder = os.path.dirname(path)
        try:
            if sys.platform.startswith('win'):
                os.startfile(folder)
            elif sys.platform == 'darwin':
                subprocess.run(['open', folder])
            else:
                subprocess.run(['xdg-open', folder])
        except Exception as e:
            messagebox.showerror(self.t('errors_title'), str(e))

    def delete_single(self, path):
        msg = self.t('confirm_msg', count=1) if HAS_TRASH else self.t('confirm_msg_permanent', count=1)
        if not messagebox.askyesno(self.t('confirm_title'), msg):
            return
        _, failed = self.delete_paths([path])
        if failed:
            messagebox.showerror(self.t('errors_title'), "\n".join(f"{p}: {e}" for p, e in failed))

    def move_selected(self):
        selected = [p for p, v in self.check_vars.items() if v.get() and os.path.exists(p)]
        if not selected:
            messagebox.showinfo(self.t('nothing_title'), self.t('nothing_msg'))
            return
        dest = filedialog.askdirectory()
        if not dest:
            return
        dest = os.path.normpath(dest)
        moved, errors = [], []
        for path in selected:
            if os.path.normcase(os.path.dirname(path)) == os.path.normcase(dest):
                continue                                         # ya está en esa carpeta
            try:
                shutil.move(path, unique_destination(dest, os.path.basename(path)))   # nunca sobrescribe
                moved.append(path)
            except Exception as e:
                errors.append(f"{path}: {e}")
        messagebox.showinfo(self.t('btn_move'), self.t('move_done', count=len(moved)))
        if errors:
            messagebox.showerror(self.t('errors_title'), "\n".join(errors))
        self.remove_from_state(moved)

    def export_report(self):
        valid = self.valid_groups()
        if not valid:
            messagebox.showinfo(self.t('nothing_title'), self.t('no_dupes_scan'))
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(["Group", "Type", "File", "FullPath", "Resolution", "SizeKB", "Recommended"])
            for gi, group, gtype in valid:
                best = self.best_of(group)
                for p in group:
                    res = self.resolutions.get(p, ("", ""))
                    writer.writerow([gi + 1, gtype, os.path.basename(p), p, f"{res[0]}x{res[1]}",
                                      f"{safe_size(p) / 1024:.0f}", "Yes" if p == best else "No"])
        messagebox.showinfo(self.t('btn_export'), self.t('export_done', path=path))

    def update_stats(self, space=0):
        self.stat_photos['val'].config(text=str(self.total_scanned) if self.has_results else "—")
        self.stat_groups['val'].config(text=str(len(self.groups)) if self.has_results else "—")
        self.stat_space['val'].config(text=human_size(space) if self.has_results else "—")
        self.update_skipped_button()

    def update_skipped_button(self):
        if self.skipped:
            self.btn_skipped.config(text=self.t('skipped_info', count=len(self.skipped)))
            self.btn_skipped.pack(anchor='w', padx=8, pady=(4, 0))
        else:
            self.btn_skipped.pack_forget()

    def open_preview(self, path):
        top = tb.Toplevel(self.win)
        top.title(f"{self.t('preview_title')} — {os.path.basename(path)}")
        try:
            img, _ = open_image_upright(path)
            img.thumbnail(PREVIEW_SIZE)
            tkimg = ImageTk.PhotoImage(img)
            lbl = tk.Label(top, image=tkimg)
            lbl.image = tkimg                      # evita que Python libere la imagen
            lbl.pack(padx=10, pady=10)
        except Exception:
            tb.Label(top, text="No se pudo cargar la imagen").pack(padx=20, pady=20)
        tb.Label(top, text=path, wraplength=560, font=("Segoe UI", 8)).pack(pady=(0, 10))

    # ---------- Selección y borrado ----------
    def select_recommended(self):
        """Marca, en TODOS los grupos, todas las fotos menos la recomendada."""
        for _, group, _ in self.valid_groups():
            best = self.best_of(group)
            for path in group:
                self.get_var(path).set(path != best)

    def select_none(self):
        for var in self.check_vars.values():
            var.set(False)

    def update_selected_info(self):
        selected = [p for p, v in self.check_vars.items() if v.get()]
        space = sum(safe_size(p) for p in selected)
        self.lbl_selected_info.config(text=self.t('selected_info', count=len(selected), space=human_size(space)))

    def delete_selected(self):
        selected = [p for p, v in self.check_vars.items() if v.get() and os.path.exists(p)]
        if not selected:
            messagebox.showinfo(self.t('nothing_title'), self.t('nothing_msg'))
            return

        # Protección: nunca permitir borrar TODAS las copias de un grupo
        sel = set(selected)
        full = [1 for _, group, _ in self.valid_groups() if all(p in sel for p in group)]
        if full:
            messagebox.showwarning(self.t('warning_title'), self.t('warn_all_selected', count=len(full)))
            return

        msg = self.t('confirm_msg', count=len(selected)) if HAS_TRASH else self.t('confirm_msg_permanent', count=len(selected))
        if not messagebox.askyesno(self.t('confirm_title'), msg):
            return

        deleted, failed = self.delete_paths(selected)
        messagebox.showinfo(self.t('confirm_title'), self.t('deleted_msg', count=len(deleted)))
        if failed:
            messagebox.showerror(self.t('errors_title'), "\n".join(f"{p}: {e}" for p, e in failed))

    def run(self):
        self.win.mainloop()


if __name__ == "__main__":
    app = DuplicateFinderApp()
    app.run()


"""
  ____    ___   ____   ____   _____  _       ____     _     _   _   ____  _____  ____  
 |  _ \  / _ \ |  _ \ |  _ \ | ____|| |     / ___|   / \   | \ | | / ___|| ____||  _ \ 
 | | | || | | || |_) || |_) ||  _|  | |    | |  _   / _ \  |  \| || |  _ |  _|  | |_) |
 | |_| || |_| ||  __/ |  __/ | |___ | |___ | |_| | / ___ \ | |\  || |_| || |___ |  _ < 
 |____/  \___/ |_|    |_|    |_____||_____| \____|/_/   \_\|_| \_| \____||_____||_| \_\

 """