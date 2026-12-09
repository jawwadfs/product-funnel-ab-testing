#!/usr/bin/env bash
set -euo pipefail

mkdir -p data/raw
curl -L -o data/raw/cookie_cats.zip "https://www.kaggle.com/api/v1/datasets/download/yufengsui/mobile-games-ab-testing"
unzip -q -o data/raw/cookie_cats.zip -d data/raw/

curl -L -o data/raw/marketing_AB.zip "https://www.kaggle.com/api/v1/datasets/download/faviovaz/marketing-ab-testing"
unzip -q -o data/raw/marketing_AB.zip -d data/raw/

curl -L -o data/raw/rees46_cosmetics.zip "https://www.kaggle.com/api/v1/datasets/download/mkechinov/ecommerce-events-history-in-cosmetics-shop"
unzip -q -o data/raw/rees46_cosmetics.zip -d data/raw/
echo "All Project 2 datasets downloaded and extracted to data/raw/"
