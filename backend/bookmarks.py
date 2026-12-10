"""Project bookmark defaults and the one-time upgrade from early presets."""
from copy import deepcopy

BOOKMARKS_VERSION = 1
DEFAULT_BOOKMARKS = [
    {'id': 'default-msd', 'name': '默沙东诊疗手册（中文专业版）', 'url': 'https://www.msdmanuals.cn/professional'},
    {'id': 'default-pubmed', 'name': 'PubMed', 'url': 'https://pubmed.ncbi.nlm.nih.gov/'},
    {'id': 'default-cma', 'name': '中华医学期刊网', 'url': 'https://www.medjournals.cn/'},
    {'id': 'default-medscape', 'name': 'Medscape', 'url': 'https://www.medscape.com/'},
    {'id': 'default-drugtrials', 'name': '国家药监局药物临床试验登记平台', 'url': 'https://www.chinadrugtrials.org.cn/'},
    {'id': 'default-nejm', 'name': 'NEJM', 'url': 'https://www.nejm.org/'},
]
LEGACY_PRESETS = {
    ('quest', 'QUEST', 'https://doi.org/10.1038/s41746-024-01258-7'),
    ('healthbench', 'HealthBench', 'https://openai.com/index/healthbench/'),
    ('omni', 'OMNI', 'https://www.jmir.org/2026/1/e100531/'),
}


def default_bookmarks():
    return [{**deepcopy(b), 'description': '', 'group': '医学参考'} for b in DEFAULT_BOOKMARKS]


def upgrade_bookmarks(links):
    """Replace unchanged legacy presets, retaining custom links and edits."""
    custom = [deepcopy(b) for b in links
              if (b.get('id'), b.get('name'), b.get('url')) not in LEGACY_PRESETS]
    result = []
    for bookmark in default_bookmarks():
        match = next((b for b in custom if b['url'].rstrip('/') == bookmark['url'].rstrip('/')), None)
        if match is not None:
            result.append(match)
            custom.remove(match)
        else:
            while any(b['id'] == bookmark['id'] for b in custom + result):
                bookmark['id'] += '-preset'
            result.append(bookmark)
    return result + custom
