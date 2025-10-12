import re
import pandas as pd
from pathlib import Path


def get_filename(url):
    """Extracting drug name from name file."""
    dernier_segment = url.rstrip('/').split('/')[-1]
    nom = re.sub(r'\W+', '_', dernier_segment).lower()
    return nom


def load_urls(fichier_excel):
    """Fetch 'Medicine URL' column from Medicine-Outputs file"""
    df_raw = pd.read_excel(fichier_excel)
    df = df_raw.iloc[8:].copy()
    df.columns = df_raw.iloc[7]
    df = df.reset_index(drop=True)
    return df



def save_logs(log_path, url, type_doc, chemin_fichier):
    """Write logs in a csv file"""
    df = pd.DataFrame([{
        "URL": url,
        "Type": type_doc,
        "Fichier": str(chemin_fichier)
    }])
    header = not Path(log_path).exists()
    df.to_csv(log_path, mode='a', index=False, header=header)


def get_unfetched_urls(file_excel, log_file, categories=None, statuses=None):
    """
    Return a list of unfetched URLs with configurable filters
    
    Args:
        file_excel (str): Path to Excel file containing medicine URLs
        log_file (str): Path to CSV log file tracking processed URLs
        categories (list, optional): List of valid categories (default: ["human"])
        statuses (list, optional): List of valid statuses (default: ["authorised"])
    
    Returns:
        list: List of URLs that need to be processed
    """
    # Set default values for filters
    categories = [cat.lower() for cat in (categories or ["human"])]
    statuses = [status.lower() for status in (statuses or ["authorised"])]
    
    try:
        df = load_urls(file_excel)
        # Filter valid URLs and normalize category/status fields
        df = df[df["Medicine URL"].notna()]
        df["Category_norm"] = df["Category"].str.strip().str.lower()
        df["Status_norm"] = df["Medicine status"].str.strip().str.lower()
        
        # Initialize or load logs
        logs = pd.read_csv(log_file) if Path(log_file).exists() else pd.DataFrame(columns=["URL", "Type", "Fichier"])
        
        # Create efficient lookup sets
        fetched_urls = set(logs["URL"].unique())
        urls_pdf = set(logs[logs["Type"] == "pdf"]["URL"])
        urls_html = set(logs[logs["Type"] == "html"]["URL"])
        
        # Apply filters
        unfetched_mask = ~df["Medicine URL"].isin(fetched_urls)
        category_mask = df["Category_norm"].isin(categories)
        status_mask = df["Status_norm"].isin(statuses)
        html_only_mask = (
            df["Medicine URL"].isin(urls_html) & 
            ~df["Medicine URL"].isin(urls_pdf) & 
            category_mask & 
            status_mask
        )
        
        return df[unfetched_mask | html_only_mask]["Medicine URL"].tolist()
        
    except Exception as e:
        raise ValueError(f"Error processing URLs: {e}")