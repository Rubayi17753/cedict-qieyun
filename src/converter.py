import pandas as pd
from tqdm import tqdm

def get_conv_dict(mandarin_to_qy_fp, fanqie_rom_fp):

    df = pd.read_csv(mandarin_to_qy_fp, header=None, names=['char_pinyin', 'qy'], sep='\t')
    df2 = pd.read_csv(fanqie_rom_fp, sep='\t')

    df = df.merge(df2, how='left', left_on='qy', right_on='Phonological Position')
    df['char_pinyin'] = list(zip(df['char_pinyin'].str[:1], df['char_pinyin'].str[1:]))
    df['qy'] = df['qy'].fillna(df['char_pinyin'].str[0])   # fill qy nans with characters

    df = df.iloc[:, [0, 3]]
    conv_dict = dict(zip(df.iloc[:, 0], df.iloc[:, 1]))
    return conv_dict

def converter(chars, pinyin, conv_dict, delim_old=' ', delim_new=' '):

    def _conv(c, p):
        if c and p:
            return str(conv_dict.get((c, p.lower()), p))  # f'[{c}{p}]')
        else:
            return ''

    pinyin = pinyin.split(delim_old)

    if len(chars) != len(pinyin):
        print(f'Uneven length: {chars} {pinyin}')
    
    out = [_conv(c, p) for c, p in zip(chars, pinyin)]
    out = delim_new.join(out)

    if not out:
        out = ''

    return out

def parse_cedict(cedict_fp):

    fin_cols = ['char_tr', 'char_sm', 'pron', 'definition']

    df = pd.read_csv(cedict_fp, header=None, names=['row'], sep='`')
    df = df[~df['row'].str.startswith('#', na=False)]
    df[['char_pron', 'definition']] = df['row'].str.split('/', n=1, expand=True)
    df[['char', 'pron']] = df['char_pron'].str.split('[', n=1, expand=True)
    df[['char_tr', 'char_sm']] = df['char'].str.split(' ', n=1, expand=True)

    # Filter out entries
    df['pron_firstchar'] = df['pron'].str[0]
    df = df[df['pron_firstchar'].str.islower()] # proper names
    
    keywords = ['old variant of']
    for k in keywords:
        df = df[~df['pron'].str.startswith(k)]

    for col in fin_cols:
        df[col] = df[col].str.strip()
    df['pron'] = df['pron'].str.strip(']')
    df['definition'] = df['definition'].str.strip('/')
    df = df[fin_cols]

    df = df.reset_index()
    return df

def get_cedict_translit(df, conv_dict):

    words = df['char_tr'].to_list()
    prons = df['pron'].to_list()
    new_prons = list(converter(word, pron, conv_dict) for word, pron in tqdm(zip(words, prons)))
    df['new_pron'] = pd.Series(new_prons)
    return df

def postprocess_get_freqs(df, mand_freq_fps, mand_freq_filenames, cc_freq_fp):

    mand_freq_cols = list(f'freq_{filename}' for filename in mand_freq_filenames)

    for col, fp in zip(mand_freq_cols, mand_freq_fps):
        df2 = pd.read_csv(fp, header=None, names=['char_sm', col], sep='\t')
        df = df.merge(df2, how='left', on='char_sm')

    df['mand_freq'] = df[mand_freq_cols].sum(axis=1)
    df['mand_freq'] = df['mand_freq'].fillna(0)

    df3 = pd.read_csv(cc_freq_fp, header=None, names=['cc_freq', 'char_tr'], sep='\t')
    df = df.merge(df3, how='left', on='char_tr')

    return df

def postprocess_misc(df):

    df['len'] = df['char_tr'].str.len()
    df['char_left'] = df['char_tr'].str[0]
    df['char_right'] = df['char_tr'].str[-1]
    return df

def main():
    
    cedict_fp = 'data/cedict_ts.u8'
    mandarin_to_qy_fp = 'data/mandarin_to_qy.tsv'
    fanqie_rom_fp = 'data/fanqie_rom.tsv'

    mand_freq_filenames = ('literature', 'news', 'technology')
    mand_freq_foldname = 'data/freqs/bcc_utf8/'
    mand_freq_fps = list(f'{mand_freq_foldname}{s}.txt' 
                            for s in mand_freq_filenames)
    cc_freq_fp = 'data/freqs/ctext_corpus'

    fp_out = 'data/result/cedict.tsv'
    
    conv_dict = get_conv_dict(mandarin_to_qy_fp, fanqie_rom_fp)

    
    df = parse_cedict(cedict_fp)
    df = get_cedict_translit(df, conv_dict)
    print('Postprocessing')
    df = postprocess_get_freqs(df, mand_freq_fps, mand_freq_filenames, cc_freq_fp)
    df = postprocess_misc(df)

    print(f'Writing to {fp_out}')
    df.to_csv(fp_out, sep='\t', header=True, index=False)

