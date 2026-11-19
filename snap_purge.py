"""
Snap Purge — Buscador de Fotos Duplicadas
============================================
Interfaz moderna (sidebar + tarjetas), selección inteligente de qué
conservar, vista previa en grande, borrado seguro a la papelera de
reciclaje, y soporte para 7 idiomas.

Instalación de dependencias:
    pip install pillow imagehash pillow-heif ttkbootstrap send2trash

Ejecutar:
    python snap_purge.py

Archivos requeridos en la misma carpeta:
    snap_purge_icon.ico   (ícono de la ventana / barra de tareas)
    snap_purge_icon.png   (ícono mostrado dentro del panel lateral)
"""

import os
import sys
import csv
import shutil
import hashlib
import threading
import subprocess
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

try:
    import ttkbootstrap as tb
    from ttkbootstrap.constants import *
    from ttkbootstrap.tooltip import ToolTip
except ImportError:
    print("Falta ttkbootstrap. Instala con: pip install ttkbootstrap")
    sys.exit(1)

try:
    import numpy as np
    from PIL import Image, ImageTk, ImageOps
except ImportError:
    print("Falta Pillow. Instala con: pip install pillow imagehash pillow-heif")
    sys.exit(1)

try:
    import imagehash
except ImportError:
    print("Falta imagehash. Instala con: pip install imagehash")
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
PHASH_THRESHOLD = 6
THEMES = ["flatly", "cosmo", "litera", "minty", "darkly", "superhero", "cyborg"]

APP_NAME = "Snap Purge"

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
               lbl_threshold="Sensibilidad de similitud",
               threshold_tooltip="Controla qué tan estricta es la detección de fotos 'similares' (no idénticas).\n\n"
                                  "• BAJO (0-4): solo marca fotos casi iguales (recomprimidas, mismo tamaño distinto formato). "
                                  "Pro: casi cero falsos positivos. Contra: puede no detectar duplicados que fueron recortados, "
                                  "rotados o editados.\n\n"
                                  "• ALTO (10-15): detecta duplicados aunque hayan sido editados o recortados. "
                                  "Contra: empieza a marcar como 'similares' fotos que en realidad son distintas pero se "
                                  "ven parecidas (mismo fondo, mismo color, misma composición, fotos de la misma escena "
                                  "tomadas seguidas).\n\n"
                                  "Recomendado: 3-6. Revisa siempre el grupo antes de borrar."),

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
               lbl_threshold="Similarity sensitivity",
               threshold_tooltip="Controls how strict the 'similar' (not identical) photo detection is.\n\n"
                                  "• LOW (0-4): only flags near-identical photos (recompressed, same shot in another format). "
                                  "Pro: almost zero false positives. Con: may miss duplicates that were cropped, rotated, or edited.\n\n"
                                  "• HIGH (10-15): catches duplicates even if edited or cropped. "
                                  "Con: starts flagging photos as 'similar' that are actually different but look alike "
                                  "(same background, same colors, same composition, burst-shot photos of the same scene).\n\n"
                                  "Recommended: 3-6. Always review the group before deleting."),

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
               lbl_threshold="Ähnlichkeitsempfindlichkeit",
               threshold_tooltip="Bestimmt, wie streng die Erkennung 'ähnlicher' (nicht identischer) Fotos ist.\n\n"
                                  "• NIEDRIG (0-4): markiert nur nahezu identische Fotos (neu komprimiert, gleiches Foto in "
                                  "anderem Format). Vorteil: fast keine Fehlalarme. Nachteil: erkennt möglicherweise keine "
                                  "zugeschnittenen, gedrehten oder bearbeiteten Duplikate.\n\n"
                                  "• HOCH (10-15): erkennt Duplikate auch nach Bearbeitung oder Zuschnitt. "
                                  "Nachteil: markiert zunehmend Fotos als 'ähnlich', die eigentlich unterschiedlich sind, "
                                  "aber ähnlich aussehen (gleicher Hintergrund, gleiche Farben, gleiche Komposition, "
                                  "Serienbilder derselben Szene).\n\n"
                                  "Empfohlen: 3-6. Überprüfe die Gruppe immer vor dem Löschen."),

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
               lbl_threshold="類似度の感度",
               threshold_tooltip="「類似」（完全一致ではない）写真の検出の厳しさを調整します。\n\n"
                                  "・低い値（0～4）：ほぼ同一の写真のみを検出します（再圧縮、別形式で保存された同じ写真など）。"
                                  "利点：誤検出がほぼゼロ。欠点：トリミングや回転、編集された重複写真を見逃す可能性があります。\n\n"
                                  "・高い値（10～15）：編集やトリミングされた重複も検出します。"
                                  "欠点：実際には異なる写真なのに似て見える写真（同じ背景、同じ色調、同じ構図、連写した写真など）も"
                                  "「類似」と判定されやすくなります。\n\n"
                                  "推奨値：3～6。削除する前に必ずグループの内容を確認してください。"),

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
               lbl_threshold="相似度灵敏度",
               threshold_tooltip="控制“相似”（非完全相同）照片检测的严格程度。\n\n"
                                  "• 低（0-4）：仅标记几乎完全相同的照片（重新压缩、格式不同的同一张照片）。"
                                  "优点：几乎没有误判。缺点：可能无法检测被裁剪、旋转或编辑过的重复照片。\n\n"
                                  "• 高（10-15）：即使照片被编辑或裁剪也能检测出重复。"
                                  "缺点：会开始把实际上不同、但看起来相似的照片（背景相同、颜色相近、构图相似、"
                                  "连拍的同一场景）标记为“相似”。\n\n"
                                  "建议值：3-6。删除前请务必检查分组内容。"),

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
               lbl_threshold="Sensibilité de similarité",
               threshold_tooltip="Contrôle la rigueur de la détection des photos 'similaires' (non identiques).\n\n"
                                  "• BAS (0-4) : ne signale que les photos presque identiques (recompressées, même photo "
                                  "dans un autre format). Avantage : quasiment aucun faux positif. Inconvénient : peut "
                                  "manquer des doublons recadrés, pivotés ou modifiés.\n\n"
                                  "• ÉLEVÉ (10-15) : détecte les doublons même modifiés ou recadrés. "
                                  "Inconvénient : commence à signaler comme 'similaires' des photos en réalité différentes "
                                  "mais qui se ressemblent (même arrière-plan, mêmes couleurs, même composition, "
                                  "photos en rafale de la même scène).\n\n"
                                  "Recommandé : 3-6. Vérifiez toujours le groupe avant de supprimer."),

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
               lbl_threshold="Чувствительность сходства",
               threshold_tooltip="Определяет, насколько строго определяются 'похожие' (не идентичные) фото.\n\n"
                                  "• НИЗКАЯ (0-4): отмечает только почти идентичные фото (пересжатые, то же фото в другом "
                                  "формате). Плюс: почти нет ложных срабатываний. Минус: может пропустить дубликаты, "
                                  "которые были обрезаны, повёрнуты или отредактированы.\n\n"
                                  "• ВЫСОКАЯ (10-15): находит дубликаты, даже если они отредактированы или обрезаны. "
                                  "Минус: начинает помечать как 'похожие' фото, которые на самом деле разные, но выглядят "
                                  "схоже (тот же фон, те же цвета, та же композиция, серия снимков одной сцены).\n\n"
                                  "Рекомендуется: 3-6. Всегда проверяйте группу перед удалением."),
}



# ======================================================================
#  Motor de detección (independiente de la interfaz)
# ======================================================================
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
    T = Image.Transpose
    return [img, img.transpose(T.ROTATE_90), img.transpose(T.ROTATE_180), img.transpose(T.ROTATE_270),
            img.transpose(T.FLIP_LEFT_RIGHT), img.transpose(T.TRANSPOSE),
            img.transpose(T.FLIP_TOP_BOTTOM), img.transpose(T.TRANSVERSE)]


def file_md5(path, chunk_size=1 << 20):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def analyze_images(files, threshold, progress=None):
    """Agrupa duplicados exactos y visualmente similares.

    - Exactos: mismo MD5.
    - Similares: promedio de la distancia de Hamming de phash y dhash (0-64) <= threshold,
      probando también las 8 rotaciones/espejos de la otra imagen.
    - TODAS las imágenes se comparan entre sí (incluidas las que ya tienen copias exactas) y
      los grupos se forman por conexión (A~B y B~C => A, B, C en el mismo grupo).

    Devuelve (grupos, tipos, resoluciones, omitidas) donde omitidas = [(ruta, error)].
    """
    md5s, sizes, skipped = {}, {}, []
    ok_paths, P, D = [], [], []

    for i, path in enumerate(files):
        try:
            md5 = file_md5(path)
            img, size = open_image_upright(path)
            img.thumbnail((256, 256))
            variants = _orientations(img)
            ph = np.array([imagehash.phash(v).hash.flatten() for v in variants])
            dh = np.array([imagehash.dhash(v).hash.flatten() for v in variants])
            md5s[path], sizes[path] = md5, size
            ok_paths.append(path)
            P.append(ph)
            D.append(dh)
        except Exception as e:
            skipped.append((path, f"{type(e).__name__}: {e}"))
        if progress:
            progress(i + 1, len(files))

    n = len(ok_paths)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # 1) Unir copias exactas
    first_by_md5 = {}
    for idx, path in enumerate(ok_paths):
        if md5s[path] in first_by_md5:
            union(first_by_md5[md5s[path]], idx)
        else:
            first_by_md5[md5s[path]] = idx

    # 2) Unir parecidas (comparación vectorizada contra todas las siguientes)
    if n > 1:
        P = np.stack(P)   # (n, 8, 64)
        D = np.stack(D)
        for i in range(n - 1):
            dp = (P[i + 1:] != P[i, 0]).sum(axis=2)   # (m, 8)
            dd = (D[i + 1:] != D[i, 0]).sum(axis=2)
            score = ((dp + dd) / 2.0).min(axis=1)
            for j in np.nonzero(score <= threshold)[0]:
                union(i, i + 1 + int(j))

    clusters = {}
    for idx in range(n):
        clusters.setdefault(find(idx), []).append(ok_paths[idx])

    groups, gtypes = [], []
    for members in clusters.values():
        if len(members) > 1:
            groups.append(sorted(members))
            gtypes.append('exact' if len({md5s[p] for p in members}) == 1 else 'similar')

    order = sorted(range(len(groups)), key=lambda g: -sum(os.path.getsize(p) for p in groups[g][1:]))
    return [groups[g] for g in order], [gtypes[g] for g in order], sizes, skipped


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


class DuplicateFinderApp:
    def __init__(self):
        self.lang = 'es'
        self.win = tb.Window(themename="flatly", title=APP_NAME, size=(1180, 760))
        self.win.minsize(950, 600)
        try:
            self.win.iconbitmap(resource_path('snap_purge_icon.ico'))
        except Exception:
            pass  # si falta el .ico, sigue funcionando con el ícono por defecto

        self.folder = None
        self.groups = []          # lista de listas de rutas
        self.group_types = []     # 'exact' o 'similar' por grupo
        self.resolutions = {}     # path -> (w,h)
        self.thumb_refs = []
        self.check_vars = {}      # path -> BooleanVar
        self.last_status = ('ready',)
        self.threshold = PHASH_THRESHOLD
        self.skipped = []
        self.total_scanned = 0
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', lambda *a: self.display_results())

        self._build_sidebar()
        self._build_content()
        self.refresh_texts()

    # ---------- UI construction ----------
    def _build_sidebar(self):
        self.sidebar = tb.Frame(self.win, bootstyle="dark", width=250)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)

        try:
            icon_img = Image.open(resource_path('snap_purge_icon.png'))
            icon_img.thumbnail((64, 64))
            self.sidebar_icon = ImageTk.PhotoImage(icon_img)
            dark_bg = self.win.style.colors.dark
            tk.Label(self.sidebar, image=self.sidebar_icon, bg=dark_bg, bd=0, highlightthickness=0).pack(pady=(20, 0))
        except Exception:
            tb.Label(self.sidebar, text="📸", font=("Segoe UI", 28), bootstyle="inverse-dark").pack(pady=(20, 0))
        tb.Label(self.sidebar, text=APP_NAME, font=("Segoe UI", 16, "bold"), bootstyle="inverse-dark").pack(pady=(4, 0))
        self.lbl_app_name = tb.Label(self.sidebar, font=("Segoe UI", 9), bootstyle="inverse-dark", wraplength=210, justify='center')
        self.lbl_app_name.pack(pady=(2, 15))

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=5)

        # Idioma
        self.lbl_lang = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_lang.pack(anchor='w', padx=15, pady=(10, 2))
        self.lang_combo = tb.Combobox(self.sidebar, values=list(LANG_NAMES.values()), state='readonly')
        self.lang_combo.set(LANG_NAMES[self.lang])
        self.lang_combo.pack(fill='x', padx=15)
        self.lang_combo.bind('<<ComboboxSelected>>', self.on_lang_change)

        # Tema
        self.lbl_theme = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_theme.pack(anchor='w', padx=15, pady=(15, 2))
        self.theme_combo = tb.Combobox(self.sidebar, values=THEMES, state='readonly')
        self.theme_combo.set("flatly")
        self.theme_combo.pack(fill='x', padx=15)
        self.theme_combo.bind('<<ComboboxSelected>>', lambda e: self.win.style.theme_use(self.theme_combo.get()))

        # Sensibilidad de similitud
        threshold_header = tb.Frame(self.sidebar, bootstyle="dark")
        threshold_header.pack(fill='x', padx=15, pady=(15, 2))
        self.lbl_threshold = tb.Label(threshold_header, bootstyle="inverse-dark")
        self.lbl_threshold.pack(side='left')
        self.lbl_threshold_info = tb.Label(threshold_header, text=" ⓘ", bootstyle="inverse-dark",
                                            font=("Segoe UI", 10, "bold"), cursor="question_arrow")
        self.lbl_threshold_info.pack(side='left')
        self.threshold_tooltip = ToolTip(self.lbl_threshold_info, text="", bootstyle="info-inverse", wraplength=320)
        self.threshold_scale = tb.Scale(self.sidebar, from_=0, to=15, orient='horizontal', bootstyle="info",
                                         command=lambda v: setattr(self, 'threshold', round(float(v))))
        self.threshold_scale.set(self.threshold)
        self.threshold_scale.pack(fill='x', padx=15)

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=15)

        # Carpeta
        self.lbl_folder_title = tb.Label(self.sidebar, bootstyle="inverse-dark")
        self.lbl_folder_title.pack(anchor='w', padx=15)
        self.btn_folder = tb.Button(self.sidebar, bootstyle="secondary", command=self.select_folder)
        self.btn_folder.pack(fill='x', padx=15, pady=(5, 5))
        self.lbl_folder_path = tb.Label(self.sidebar, bootstyle="inverse-dark", wraplength=210, font=("Segoe UI", 8))
        self.lbl_folder_path.pack(anchor='w', padx=15)

        self.btn_scan = tb.Button(self.sidebar, bootstyle="primary", command=self.start_scan, state='disabled')
        self.btn_scan.pack(fill='x', padx=15, pady=(15, 5))

        self.progress = tb.Progressbar(self.sidebar, bootstyle="info-striped", mode='determinate')
        self.progress.pack(fill='x', padx=15, pady=(5, 5))

        self.lbl_status = tb.Label(self.sidebar, bootstyle="inverse-dark", wraplength=210, font=("Segoe UI", 9))
        self.lbl_status.pack(anchor='w', padx=15, pady=(5, 15))

        tb.Separator(self.sidebar, bootstyle="secondary").pack(fill='x', padx=15, pady=5)

        # Stats
        self.stat_photos = self._make_stat_row()
        self.stat_groups = self._make_stat_row()
        self.stat_space = self._make_stat_row()
        self.btn_skipped = tb.Button(self.sidebar, bootstyle="warning-link", command=self.show_skipped)

    def _make_stat_row(self):
        row = tb.Frame(self.sidebar, bootstyle="dark")
        row.pack(fill='x', padx=15, pady=6)
        lbl_name = tb.Label(row, bootstyle="inverse-dark", font=("Segoe UI", 9))
        lbl_name.pack(anchor='w')
        lbl_val = tb.Label(row, text="—", bootstyle="inverse-dark", font=("Segoe UI", 14, "bold"))
        lbl_val.pack(anchor='w')
        return {'name': lbl_name, 'val': lbl_val}

    def _build_content(self):
        content = tb.Frame(self.win)
        content.pack(side='left', fill='both', expand=True)

        search_row = tb.Frame(content)
        search_row.pack(fill='x', padx=15, pady=(10, 0))
        self.lbl_search = tb.Label(search_row, font=("Segoe UI", 9), bootstyle="secondary")
        self.lbl_search.pack(anchor='w')
        self.search_entry = tb.Entry(search_row, textvariable=self.search_var)
        self.search_entry.pack(fill='x', pady=(2, 0))

        actions = tb.Frame(content)
        actions.pack(fill='x', padx=15, pady=10)
        self.btn_recommended = tb.Button(actions, bootstyle="info-outline", command=self.select_recommended)
        self.btn_recommended.pack(side='left')
        self.btn_none = tb.Button(actions, bootstyle="secondary-outline", command=self.select_none)
        self.btn_none.pack(side='left', padx=8)
        self.btn_move = tb.Button(actions, bootstyle="warning-outline", command=self.move_selected)
        self.btn_move.pack(side='left', padx=8)
        self.btn_export = tb.Button(actions, bootstyle="secondary-outline", command=self.export_report)
        self.btn_export.pack(side='left', padx=8)
        self.btn_delete = tb.Button(actions, bootstyle="danger", command=self.delete_selected)
        self.btn_delete.pack(side='right')
        self.lbl_selected_info = tb.Label(actions, font=("Segoe UI", 9))
        self.lbl_selected_info.pack(side='right', padx=12)

        canvas_frame = tb.Frame(content)
        canvas_frame.pack(fill='both', expand=True, padx=15, pady=(0, 10))

        self.canvas = tk.Canvas(canvas_frame, highlightthickness=0)
        scrollbar = tb.Scrollbar(canvas_frame, orient='vertical', command=self.canvas.yview, bootstyle="round")
        self.scroll_frame = tb.Frame(self.canvas)

        self.scroll_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor='nw')
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        self.show_empty_placeholder()

    def show_empty_placeholder(self):
        """(Re)crea el mensaje de 'sin resultados aún'. Se recrea siempre en vez de
        reutilizar un widget guardado, porque display_results() borra todo el
        contenido de scroll_frame y una referencia vieja quedaría inválida."""
        for w in self.scroll_frame.winfo_children():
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
        self.btn_scan.config(text=self.t('btn_scan'))
        self.stat_photos['name'].config(text=self.t('stat_photos'))
        self.stat_groups['name'].config(text=self.t('stat_groups'))
        self.stat_space['name'].config(text=self.t('stat_space'))
        self.btn_recommended.config(text=self.t('btn_recommended'))
        self.btn_none.config(text=self.t('btn_none'))
        self.btn_move.config(text=self.t('btn_move'))
        self.btn_export.config(text=self.t('btn_export'))
        self.btn_delete.config(text=self.t('btn_delete'))
        self.lbl_threshold.config(text=self.t('lbl_threshold'))
        self.update_skipped_button()
        self.threshold_tooltip.text = self.t('threshold_tooltip')
        self.lbl_search.config(text=self.t('search_placeholder'))
        self.refresh_status()
        self.update_selected_info()
        if self.groups:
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
        elif kind == 'found':
            self.lbl_status.config(text=self.t('status_found', groups=self.last_status[1], dupes=self.last_status[2], space=human_size(self.last_status[3])))

    # ---------- Folder / scan ----------
    def select_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.folder = os.path.normpath(path)
            self.lbl_folder_path.config(text=path)
            self.btn_scan.config(state='normal')

    def start_scan(self):
        self.btn_scan.config(state='disabled', text=self.t('btn_scanning'))
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        self.groups, self.group_types, self.resolutions = [], [], {}
        self.skipped, self.total_scanned = [], 0
        self.check_vars, self.thumb_refs = {}, []
        threading.Thread(target=self.scan_folder, daemon=True).start()

    def scan_folder(self):
        files = []
        for root_dir, _, filenames in os.walk(self.folder):
            for fn in filenames:
                if Path(fn).suffix.lower() in SUPPORTED_EXT:
                    files.append(os.path.normpath(os.path.join(root_dir, fn)))

        total = len(files)
        self.last_status = ('analyzing', 0, total)
        self.win.after(0, self.refresh_status)
        self.win.after(0, lambda: self.progress.config(maximum=max(total, 1), value=0))

        def on_progress(done, total_files):
            self.win.after(0, lambda v=done: self.progress.config(value=v))
            if done % 3 == 0 or done == total_files:
                self.last_status = ('analyzing', done, total_files)
                self.win.after(0, self.refresh_status)

        groups, gtypes, sizes, skipped = analyze_images(files, self.threshold, on_progress)
        self.groups, self.group_types = groups, gtypes
        self.resolutions = sizes
        self.skipped = skipped
        self.total_scanned = total - len(skipped)
        self.win.after(0, self.display_results)

    def show_skipped(self):
        top = tb.Toplevel(self.win)
        top.title(self.t('skipped_title'))
        top.geometry("720x360")
        txt = tk.Text(top, wrap='none')
        txt.pack(fill='both', expand=True, padx=8, pady=8)
        for path, err in self.skipped:
            txt.insert('end', f"{path}\n    -> {err}\n\n")
        txt.config(state='disabled')

    # ---------- Results ----------
    def display_results(self):
        self.btn_scan.config(state='normal', text=self.t('btn_scan'))
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        self.thumb_refs = []

        if not self.groups:
            self.last_status = ('none',)
            tb.Label(self.scroll_frame, text=self.t('status_none'), font=("Segoe UI", 12), bootstyle="success").pack(pady=40)
            self.refresh_status()
            self.update_stats()
            return

        total_dupes = sum(len(g) - 1 for g in self.groups)
        total_space = sum(sum(os.path.getsize(p) for p in g[1:] if os.path.exists(p)) for g in self.groups)
        self.last_status = ('found', len(self.groups), total_dupes, total_space)
        self.refresh_status()
        self.update_stats(total_space)

        query = self.search_var.get().strip().lower()

        for gi, (group, gtype) in enumerate(zip(self.groups, self.group_types)):
            group = [p for p in group if os.path.exists(p)]
            if len(group) < 2:
                continue
            if query and not any(query in os.path.basename(p).lower() for p in group):
                continue

            card = tb.Frame(self.scroll_frame, bootstyle="light", padding=10)
            card.pack(fill='x', pady=8)

            header = tb.Frame(card)
            header.pack(fill='x', anchor='w')
            tb.Label(header, text=self.t('group_title', n=gi + 1, count=len(group)), font=("Segoe UI", 11, "bold")).pack(side='left')
            tag_style = "success" if gtype == 'exact' else "warning"
            tag_text = self.t('tag_exact') if gtype == 'exact' else self.t('tag_similar')
            tb.Label(header, text=tag_text, bootstyle=f"{tag_style}-inverse", padding=(8, 2)).pack(side='left', padx=10)

            # Determinar recomendado (mejor resolución, luego mayor tamaño)
            best = max(group, key=lambda p: (self.resolutions.get(p, (0, 0))[0] * self.resolutions.get(p, (0, 0))[1], os.path.getsize(p)))

            items_frame = tb.Frame(card)
            items_frame.pack(fill='x', pady=(8, 0))

            for path in group:
                item = tb.Frame(items_frame, bootstyle="secondary", padding=6)
                item.pack(side='left', padx=6, pady=4)

                try:
                    img, _ = open_image_upright(path)
                    img.thumbnail(THUMB_SIZE)
                    tkimg = ImageTk.PhotoImage(img)
                    self.thumb_refs.append(tkimg)
                    img_lbl = tk.Label(item, image=tkimg, cursor="hand2")
                    img_lbl.pack()
                    img_lbl.bind("<Button-1>", lambda e, p=path: self.open_preview(p))
                    img_lbl.bind("<Button-3>", lambda e, p=path: self.show_context_menu(e, p))
                except Exception:
                    tb.Label(item, text="?", width=15).pack()

                if path == best:
                    tb.Label(item, text=self.t('keep_badge'), bootstyle="success", font=("Segoe UI", 8, "bold")).pack()

                var = self.check_vars.get(path, tk.BooleanVar(value=False))
                var.trace_add('write', lambda *a: self.update_selected_info())
                self.check_vars[path] = var
                size_kb = os.path.getsize(path) / 1024
                res = self.resolutions.get(path)
                res_txt = f"{res[0]}x{res[1]}" if res else ""
                name_lbl = tb.Checkbutton(item, text=f"{os.path.basename(path)}\n{res_txt} · {size_kb:.0f} KB", variable=var,
                                           bootstyle="round-toggle")
                name_lbl.pack()
                name_lbl.bind("<Button-3>", lambda e, p=path: self.show_context_menu(e, p))

        self.update_selected_info()

    def show_context_menu(self, event, path):
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label=self.t('ctx_rename'), command=lambda: self.rename_file(path))
        menu.add_command(label=self.t('ctx_open_location'), command=lambda: self.open_location(path))
        menu.add_separator()
        menu.add_command(label=self.t('ctx_delete_this'), command=lambda: self.delete_single(path))
        menu.tk_popup(event.x_root, event.y_root)

    # ---------- Rename / move / open location / export ----------
    def rename_file(self, path):
        current_name = os.path.basename(path)
        new_name = simpledialog.askstring(self.t('rename_title'), self.t('rename_prompt'), initialvalue=current_name, parent=self.win)
        if not new_name or new_name == current_name:
            return
        new_path = os.path.normpath(os.path.join(os.path.dirname(path), new_name))
        if os.path.exists(new_path):
            messagebox.showerror(self.t('errors_title'), self.t('rename_exists'))
            return
        try:
            os.rename(path, new_path)
        except Exception as e:
            messagebox.showerror(self.t('errors_title'), self.t('rename_error', error=e))
            return

        # Actualizar referencias internas: grupos, checkboxes y resoluciones
        for group in self.groups:
            if path in group:
                group[group.index(path)] = new_path
        if path in self.check_vars:
            self.check_vars[new_path] = self.check_vars.pop(path)
        if path in self.resolutions:
            self.resolutions[new_path] = self.resolutions.pop(path)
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
        if not messagebox.askyesno(self.t('confirm_title'), self.t('confirm_msg', count=1) if HAS_TRASH else self.t('confirm_msg_permanent', count=1)):
            return
        try:
            if HAS_TRASH:
                send2trash(os.path.normpath(path))
            else:
                os.remove(path)
        except Exception as e:
            try:
                os.remove(path)
            except Exception as e2:
                messagebox.showerror(self.t('errors_title'), str(e2))
                return
        for group in self.groups:
            if path in group:
                group.remove(path)
        self.check_vars.pop(path, None)
        self.display_results()

    def move_selected(self):
        selected = [p for p, v in self.check_vars.items() if v.get() and os.path.exists(p)]
        if not selected:
            messagebox.showinfo(self.t('nothing_title'), self.t('nothing_msg'))
            return
        dest = filedialog.askdirectory()
        if not dest:
            return
        errors = []
        for path in selected:
            try:
                shutil.move(path, os.path.join(dest, os.path.basename(path)))
                for group in self.groups:
                    if path in group:
                        group.remove(path)
                self.check_vars.pop(path, None)
            except Exception as e:
                errors.append(f"{path}: {e}")
        messagebox.showinfo(self.t('btn_move'), self.t('move_done', count=len(selected) - len(errors)))
        if errors:
            messagebox.showerror(self.t('errors_title'), "\n".join(errors))
        self.display_results()

    def export_report(self):
        if not self.groups:
            messagebox.showinfo(self.t('nothing_title'), self.t('no_dupes_scan'))
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(["Group", "Type", "File", "FullPath", "Resolution", "SizeKB", "Recommended"])
            for gi, (group, gtype) in enumerate(zip(self.groups, self.group_types)):
                group = [p for p in group if os.path.exists(p)]
                if len(group) < 2:
                    continue
                best = max(group, key=lambda p: (self.resolutions.get(p, (0, 0))[0] * self.resolutions.get(p, (0, 0))[1], os.path.getsize(p)))
                for p in group:
                    res = self.resolutions.get(p, ("", ""))
                    writer.writerow([gi + 1, gtype, os.path.basename(p), p, f"{res[0]}x{res[1]}",
                                      f"{os.path.getsize(p) / 1024:.0f}", "Yes" if p == best else "No"])
        messagebox.showinfo(self.t('btn_export'), self.t('export_done', path=path))

    def update_stats(self, space=0):
        self.stat_photos['val'].config(text=str(self.total_scanned))
        self.stat_groups['val'].config(text=str(len(self.groups)))
        self.stat_space['val'].config(text=human_size(space))
        self.update_skipped_button()

    def update_skipped_button(self):
        if self.skipped:
            self.btn_skipped.config(text=self.t('skipped_info', count=len(self.skipped)))
            self.btn_skipped.pack(anchor='w', padx=10, pady=(6, 0))
        else:
            self.btn_skipped.pack_forget()

    def open_preview(self, path):
        top = tb.Toplevel(self.win)
        top.title(f"{self.t('preview_title')} — {os.path.basename(path)}")
        try:
            img, _ = open_image_upright(path)
            img.thumbnail(PREVIEW_SIZE)
            tkimg = ImageTk.PhotoImage(img)
            self.thumb_refs.append(tkimg)
            tk.Label(top, image=tkimg).pack(padx=10, pady=10)
        except Exception:
            tb.Label(top, text="No se pudo cargar la imagen").pack(padx=20, pady=20)
        tb.Label(top, text=path, wraplength=560, font=("Segoe UI", 8)).pack(pady=(0, 10))

    # ---------- Selection & deletion ----------
    def select_recommended(self):
        for group in self.groups:
            best = max(group, key=lambda p: (self.resolutions.get(p, (0, 0))[0] * self.resolutions.get(p, (0, 0))[1], os.path.getsize(p)))
            for path in group:
                if path in self.check_vars:
                    self.check_vars[path].set(path != best)

    def select_none(self):
        for var in self.check_vars.values():
            var.set(False)

    def update_selected_info(self):
        selected = [p for p, v in self.check_vars.items() if v.get()]
        space = sum(os.path.getsize(p) for p in selected if os.path.exists(p))
        self.lbl_selected_info.config(text=self.t('selected_info', count=len(selected), space=human_size(space)))

    def delete_selected(self):
        to_delete = [p for p, v in self.check_vars.items() if v.get()]
        if not to_delete:
            messagebox.showinfo(self.t('nothing_title'), self.t('nothing_msg'))
            return

        msg = self.t('confirm_msg', count=len(to_delete)) if HAS_TRASH else self.t('confirm_msg_permanent', count=len(to_delete))
        if not messagebox.askyesno(self.t('confirm_title'), msg):
            return

        errors = []
        for path in to_delete:
            path = os.path.normpath(path)
            try:
                if HAS_TRASH:
                    send2trash(path)
                else:
                    os.remove(path)
            except Exception as e:
                # Respaldo: si falla el envío a la papelera (bug conocido de send2trash
                # en Windows con ciertas rutas), se intenta un borrado directo.
                try:
                    os.remove(path)
                except Exception as e2:
                    errors.append(f"{path}: {e2}")

        messagebox.showinfo(self.t('confirm_title'), self.t('deleted_msg', count=len(to_delete) - len(errors)))
        if errors:
            messagebox.showerror(self.t('errors_title'), "\n".join(errors))

        self.start_scan()

    def run(self):
        self.win.mainloop()


if __name__ == "__main__":
    app = DuplicateFinderApp()
    app.run()
