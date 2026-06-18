"""Analyze scraped results from Google Maps."""

import pandas as pd
import sys
from pathlib import Path


def load_results(csv_file: str = "data/riyadh_construction_companies.csv") -> pd.DataFrame:
    """Load results from CSV file."""
    csv_path = Path(csv_file)

    if not csv_path.exists():
        print(f"Error: {csv_file} not found!")
        print("Please run the scraper first: python scraper.py")
        sys.exit(1)

    try:
        df = pd.read_csv(csv_path, encoding='utf-8-sig')
        return df
    except Exception as e:
        print(f"Error loading CSV: {e}")
        sys.exit(1)


def print_summary(df: pd.DataFrame):
    """Print summary statistics."""
    print("\n" + "="*70)
    print("SCRAPING RESULTS SUMMARY")
    print("="*70)

    print(f"\nTotal companies scraped: {len(df)}")

    print(f"\n{'Data Completeness:':<30}")
    print(f"{'  Companies with phone:':<30} {df['phone'].notna().sum():>5} ({df['phone'].notna().sum()/len(df)*100:>5.1f}%)")
    print(f"{'  Companies with website:':<30} {df['website'].notna().sum():>5} ({df['website'].notna().sum()/len(df)*100:>5.1f}%)")
    print(f"{'  Companies with address:':<30} {df['address'].notna().sum():>5} ({df['address'].notna().sum()/len(df)*100:>5.1f}%)")
    print(f"{'  Companies with rating:':<30} {df['rating'].notna().sum():>5} ({df['rating'].notna().sum()/len(df)*100:>5.1f}%)")
    print(f"{'  Companies with reviews:':<30} {df['reviews'].notna().sum():>5} ({df['reviews'].notna().sum()/len(df)*100:>5.1f}%)")

    if df['rating'].notna().any():
        print(f"\n{'Rating Statistics:':<30}")
        print(f"{'  Average rating:':<30} {df['rating'].mean():>5.2f}")
        print(f"{'  Highest rating:':<30} {df['rating'].max():>5.1f}")
        print(f"{'  Lowest rating:':<30} {df['rating'].min():>5.1f}")
        print(f"{'  Median rating:':<30} {df['rating'].median():>5.1f}")

    if df['reviews'].notna().any():
        print(f"\n{'Review Statistics:':<30}")
        print(f"{'  Total reviews:':<30} {df['reviews'].sum():>5.0f}")
        print(f"{'  Average reviews per company:':<30} {df['reviews'].mean():>5.1f}")
        print(f"{'  Most reviewed company:':<30} {df['reviews'].max():>5.0f} reviews")


def print_top_companies(df: pd.DataFrame, n: int = 10):
    """Print top N companies by rating."""
    print(f"\n{'='*70}")
    print(f"TOP {n} COMPANIES BY RATING")
    print("="*70)

    if df['rating'].notna().any():
        top_df = df.nlargest(n, 'rating')[['company_name', 'rating', 'reviews', 'phone']]

        for idx, (_, row) in enumerate(top_df.iterrows(), 1):
            print(f"\n{idx}. {row['company_name']}")
            print(f"   Rating: {row['rating']:.1f} | Reviews: {row['reviews']:.0f} | Phone: {row['phone']}")
    else:
        print("\nNo ratings available")


def print_most_reviewed(df: pd.DataFrame, n: int = 10):
    """Print top N most reviewed companies."""
    print(f"\n{'='*70}")
    print(f"TOP {n} MOST REVIEWED COMPANIES")
    print("="*70)

    if df['reviews'].notna().any():
        top_df = df.nlargest(n, 'reviews')[['company_name', 'rating', 'reviews', 'phone']]

        for idx, (_, row) in enumerate(top_df.iterrows(), 1):
            print(f"\n{idx}. {row['company_name']}")
            print(f"   Reviews: {row['reviews']:.0f} | Rating: {row['rating']:.1f} | Phone: {row['phone']}")
    else:
        print("\nNo review data available")


def export_filtered_results(df: pd.DataFrame):
    """Export filtered results to separate CSV files."""
    print(f"\n{'='*70}")
    print("EXPORTING FILTERED RESULTS")
    print("="*70)

    # High-rated companies (4+ stars)
    high_rated = df[df['rating'] >= 4.0]
    if not high_rated.empty:
        output_file = "high_rated_companies.csv"
        high_rated.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"\n✓ Exported {len(high_rated)} companies with 4+ stars to {output_file}")

    # Companies with websites
    with_website = df[df['website'].notna()]
    if not with_website.empty:
        output_file = "companies_with_websites.csv"
        with_website.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"✓ Exported {len(with_website)} companies with websites to {output_file}")

    # Complete profiles (have phone, website, and rating)
    complete = df[
        df['phone'].notna() &
        df['website'].notna() &
        df['rating'].notna()
    ]
    if not complete.empty:
        output_file = "complete_profiles.csv"
        complete.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"✓ Exported {len(complete)} companies with complete profiles to {output_file}")


def main():
    """Main analysis function."""
    print("="*70)
    print("RIYADH CONSTRUCTION COMPANIES - RESULTS ANALYZER")
    print("="*70)

    # Load results
    df = load_results()

    # Print all analyses
    print_summary(df)
    print_top_companies(df, n=10)
    print_most_reviewed(df, n=10)
    export_filtered_results(df)

    print("\n" + "="*70)
    print("ANALYSIS COMPLETE!")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
