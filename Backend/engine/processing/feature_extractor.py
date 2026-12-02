import os 

import math
import re
import urllib.parse
import requests
from collections import Counter

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from tqdm import tqdm

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler, LabelEncoder
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score
from sklearn.utils.class_weight import compute_class_weight
from sklearn.ensemble import RandomForestClassifier

from imblearn.over_sampling import SMOTE

def length_features(url):
    return {
        "url_length": len(url),
        "hostname_length": len(url.split('/')[0]),
        "path_length": len(url.split('/', 1)[1]) if '/' in url else 0,
        "num_subdirectories": url.count('/')
    }

def char_features(url):
    return {
        "num_digits": sum(c.isdigit() for c in url),
        "num_letters": sum(c.isalpha() for c in url),
        "num_special_chars": len(re.findall(r'[^a-zA-Z0-9]', url)),
        "num_dots": url.count('.'),
        "num_hyphens": url.count('-'),
        "num_underscores": url.count('_'),
        "num_at": url.count('@'),
        "num_question": url.count('?'),
        "num_equal": url.count('='),
        "num_percent": url.count('%')
    }

def token_features(url):
    tokens = re.split(r'[./?=&\-_]', str(url))
    
    valid_tokens = [t for t in tokens if len(t) > 0]
    
    if len(valid_tokens) == 0:
        return {
            "num_tokens": 0,
            "avg_token_length": 0,
            "longest_token_length": 0
        }
    
    return {
        "num_tokens": len(valid_tokens),
        "avg_token_length": np.mean([len(t) for t in valid_tokens]),
        "longest_token_length": max([len(t) for t in valid_tokens])
    }

suspicious_words = [
    "login", "verify", "update", "secure", "account",
    "bank", "paypal", "signin", "free", "bonus"
]

def suspicious_features(url):
    return {
        f"has_{word}": int(word in url.lower())
        for word in suspicious_words
    }

def shannon_entropy(url):
    prob = [float(url.count(c)) / len(url) for c in set(url)]
    return -sum([p * math.log2(p) for p in prob])

def entropy_feature(url):
    return {"url_entropy": shannon_entropy(url)}

def domain_features(url):
    return {
        "has_ip_address": int(bool(re.search(r'\d+\.\d+\.\d+\.\d+', url))),
        "has_https": int("https" in url.lower()),
        "tld_length": len(url.split('.')[-1]) if '.' in url else 0,
        "num_subdomains": url.count('.') - 1 if url.count('.') > 1 else 0
    }

def extract_all_features(url):
    try:
        features = {}
        features.update(length_features(url))
        features.update(char_features(url))
        features.update(token_features(url))
        features.update(suspicious_features(url))
        features.update(domain_features(url))
        features.update(entropy_feature(url))
        return features
    except:
        return {}


url = input("Enter url: ")
feature_set = extract_all_features(url)
print(feature_set)