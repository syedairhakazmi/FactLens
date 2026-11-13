"""build offline translated copies of the evidence corpora with nllb (no api cost)

urdu passages are translated to english  -> data/corpus_urdu_en.jsonl
english passages are translated to urdu  -> data/corpus_en_ur.jsonl

usage (run from backend/):
    python scripts/build_translated_corpus.py                       # both directions, small corpora, every passage
    python scripts/build_translated_corpus.py --source full --top-n 3000
    python scripts/build_translated_corpus.py --direction ur2en --include-fake

the script resumes: passages already in the output file are skipped, so it can be stopped and restarted.
"""

import argparse
import json
import math
import os
import re
import sys
import time
from collections import Counter

BACKEND_DIR = os.path.abspath (os.path.join (os.path.dirname (__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert (0, BACKEND_DIR)

import app  # noqa: F401  (sets USE_TF=0 before transformers is imported)
from app.retrieval.searcher import _tokenize, load_dataset_from_file
from app.retrieval.urdu_preprocessor import tokenize_urdu
from app.translation.translator import is_urdu

NLLB_MODEL = "facebook/nllb-200-distilled-600M"
NLLB_CODES = {"en": "eng_Latn", "ur": "urd_Arab"}

DATA_DIR = os.path.join (BACKEND_DIR, "data")

# source corpus files keyed by language, then by size
SOURCE_FILES = {
    "en": {"sample": "corpus.jsonl", "full": "corpus_full.jsonl"},
    "ur": {"sample": "corpus_urdu_sample.jsonl", "full": "corpus_urdu.jsonl"},
}

# output files keyed by source language (the passage language before translation)
OUTPUT_FILES = {"ur": "corpus_urdu_en.jsonl", "en": "corpus_en_ur.jsonl"}
CACHE_FILES = {"ur": "corpus_urdu_en_embeddings.npy", "en": "corpus_en_ur_embeddings.npy"}

LANGUAGE_NAMES = {"en": "English", "ur": "Urdu"}

def split_sentences (text):
    # split on english and urdu sentence enders so each nllb input stays short
    if text is None:
        return []
    parts = re.split (r"(?<=[\.\!\?۔؟])\s+", text.strip ())
    sentences = []
    for part in parts:
        if len (part.strip ()) > 0:
            sentences.append (part.strip ())
    return sentences

def detect_language (text):
    # urdu if the text is mostly arabic script, otherwise english
    if is_urdu (text):
        return "ur"
    return "en"

def is_fake_passage (record):
    # urdu news datasets label fabricated articles in the title or source
    title = str (record.get ("title", "")).lower ()
    source = str (record.get ("source", "")).lower ()
    return "fake" in title or "fake" in source

def select_frequent_passages (passages, lang, top_n):
    # rank passages by how many frequent topic words they contain and keep the top n
    if top_n is None or top_n <= 0 or top_n >= len (passages):
        return list (passages)

    tokenize_fn = tokenize_urdu if lang == "ur" else _tokenize
    passage_words = []
    for record in passages:
        passage_words.append (set (tokenize_fn (record.get ("text", ""))))

    document_frequency = Counter ()
    for words in passage_words:
        document_frequency.update (words)

    # topic words appear in at least 3 passages but in no more than 30% of them (those are generic)
    total = len (passages)
    frequent_words = {}
    for word, count in document_frequency.items ():
        if count >= 3 and count <= 0.3 * total and not word.isdigit ():
            frequent_words [word] = count

    scored = []
    for index, words in enumerate (passage_words):
        score = 0.0
        for word in words:
            if word in frequent_words:
                score = score + math.log (frequent_words [word])
        scored.append ((score, index))

    scored.sort (key = lambda pair: (-pair [0], pair [1]))
    selected = []
    for score, index in scored [:top_n]:
        selected.append (passages [index])
    return selected

class NllbTranslator:
    # offline nllb translator, uses the gpu with half precision when available
    def __init__ (self, device = None, batch_size = 16):
        import torch
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

        self.torch = torch
        if device is None:
            device = "cuda" if torch.cuda.is_available () else "cpu"
        self.device = device
        self.batch_size = batch_size
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained (NLLB_MODEL)
        self.model = AutoModelForSeq2SeqLM.from_pretrained (NLLB_MODEL, dtype = dtype).to (device)
        self.model.eval ()

    def translate (self, sentences, source_lang, target_lang):
        if len (sentences) == 0:
            return []
        self.tokenizer.src_lang = NLLB_CODES [source_lang]
        target_token_id = self.tokenizer.convert_tokens_to_ids (NLLB_CODES [target_lang])

        # translate longest first so each batch has similar lengths, then restore order
        order = sorted (range (len (sentences)), key = lambda i: -len (sentences [i]))
        results = [""] * len (sentences)
        for start in range (0, len (order), self.batch_size):
            batch_indices = order [start:start + self.batch_size]
            batch_texts = [sentences [i] for i in batch_indices]
            encoded = self.tokenizer (batch_texts, return_tensors = "pt", padding = True, truncation = True, max_length = 256)
            encoded = encoded.to (self.device)
            with self.torch.inference_mode ():
                generated = self.model.generate (
                    **encoded,
                    forced_bos_token_id = target_token_id,
                    max_new_tokens = 256,
                    num_beams = 2,
                )
            decoded = self.tokenizer.batch_decode (generated, skip_special_tokens = True)
            for position, text in zip (batch_indices, decoded):
                results [position] = text.strip ()
        return results

def load_done_ids (output_path):
    # ids already written, so a restarted run skips them
    done = set ()
    if os.path.exists (output_path):
        with open (output_path, "r", encoding = "utf-8") as file:
            for line in file:
                line = line.strip ()
                if len (line) > 0:
                    try:
                        done.add (json.loads (line).get ("id", ""))
                    except json.JSONDecodeError:
                        continue
    return done

def build_translated_record (record, translated_text, source_lang):
    target_lang = "en" if source_lang == "ur" else "ur"
    return {
        "id": record.get ("id", ""),
        "title": record.get ("title", ""),
        "source": record.get ("source", "Local corpus") + " (machine-translated from " + LANGUAGE_NAMES [source_lang] + ")",
        "text": translated_text,
        "original_text": record.get ("text", ""),
        "original_lang": source_lang,
        "lang": target_lang,
    }

def translate_corpus (translator, source_lang, source_size, top_n, include_fake, chunk_size):
    target_lang = "en" if source_lang == "ur" else "ur"
    source_path = os.path.join (DATA_DIR, SOURCE_FILES [source_lang] [source_size])
    output_path = os.path.join (DATA_DIR, OUTPUT_FILES [source_lang])
    cache_path = os.path.join (DATA_DIR, CACHE_FILES [source_lang])

    passages = load_dataset_from_file (source_path)
    print ("\n" + LANGUAGE_NAMES [source_lang] + " -> " + LANGUAGE_NAMES [target_lang] + ": " + str (len (passages)) + " passages in " + os.path.basename (source_path))

    # 1. detect language: passages already in the target language are copied as they are
    matching = []
    already_target = []
    fake_skipped = 0
    for record in passages:
        if not include_fake and is_fake_passage (record):
            fake_skipped = fake_skipped + 1
            continue
        if detect_language (record.get ("text", "")) == source_lang:
            matching.append (record)
        else:
            already_target.append (record)
    print ("  " + str (len (already_target)) + " already in " + LANGUAGE_NAMES [target_lang] + " (copied as is), " + str (fake_skipped) + " labelled fake (skipped)")

    # 2. keep the passages with the most frequent topic words
    selected = select_frequent_passages (matching, source_lang, top_n)
    done_ids = load_done_ids (output_path)
    pending = [record for record in selected if record.get ("id", "") not in done_ids]
    copies = [record for record in already_target if record.get ("id", "") not in done_ids]
    print ("  selected " + str (len (selected)) + ", already translated " + str (len (selected) - len (pending)) + ", to translate " + str (len (pending)))

    started = time.time ()
    written = 0
    with open (output_path, "a", encoding = "utf-8") as output_file:
        for record in copies:
            copied = dict (record)
            copied ["lang"] = target_lang
            output_file.write (json.dumps (copied, ensure_ascii = False) + "\n")
            written = written + 1

        # 3. translate sentence by sentence in chunks and append to the output file
        for start in range (0, len (pending), chunk_size):
            chunk = pending [start:start + chunk_size]
            sentence_lists = [split_sentences (record.get ("text", "")) for record in chunk]
            unique_sentences = list (dict.fromkeys (sentence for sentences in sentence_lists for sentence in sentences))
            translations = dict (zip (unique_sentences, translator.translate (unique_sentences, source_lang, target_lang)))

            for record, sentences in zip (chunk, sentence_lists):
                translated_text = " ".join (translations [sentence] for sentence in sentences if len (translations [sentence]) > 0)
                if len (translated_text) == 0:
                    continue
                output_file.write (json.dumps (build_translated_record (record, translated_text, source_lang), ensure_ascii = False) + "\n")
                written = written + 1
            output_file.flush ()

            elapsed = time.time () - started
            print ("  " + str (min (start + chunk_size, len (pending))) + "/" + str (len (pending)) + " passages (" + str (round (elapsed, 1)) + "s)")

    # 4. the embedding cache no longer matches the file, so drop it and let the index rebuild it
    if written > 0 and os.path.exists (cache_path):
        os.remove (cache_path)
    print ("  wrote " + str (written) + " passages to " + os.path.basename (output_path))
    return written

def main ():
    parser = argparse.ArgumentParser (description = "translate evidence corpora offline with nllb")
    parser.add_argument ("--direction", choices = ["both", "ur2en", "en2ur"], default = "both")
    parser.add_argument ("--source", choices = ["sample", "full"], default = "sample", help = "sample = small corpora the app uses by default")
    parser.add_argument ("--top-n", type = int, default = 0, help = "keep only the n passages with the most frequent topic words (0 = all)")
    parser.add_argument ("--include-fake", action = "store_true", help = "also translate urdu passages labelled fake")
    parser.add_argument ("--batch-size", type = int, default = 16)
    parser.add_argument ("--chunk-size", type = int, default = 32, help = "passages translated per progress step")
    parser.add_argument ("--device", default = None, help = "cuda or cpu (default: cuda if available)")
    args = parser.parse_args ()

    translator = NllbTranslator (device = args.device, batch_size = args.batch_size)
    print ("loaded " + NLLB_MODEL + " on " + translator.device)

    source_langs = []
    if args.direction in ("both", "ur2en"):
        source_langs.append ("ur")
    if args.direction in ("both", "en2ur"):
        source_langs.append ("en")

    for source_lang in source_langs:
        translate_corpus (translator, source_lang, args.source, args.top_n, args.include_fake, args.chunk_size)

if __name__ == "__main__":
    main ()
