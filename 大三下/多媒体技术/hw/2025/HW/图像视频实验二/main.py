import os
import argparse
from tqdm import tqdm
from query import get_hist_path, retrieve_images, calculate_precision, save_results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Image retrieval based on histogram or SIFT.")
    parser.add_argument('--bins', type=int, choices=[16, 128], default=16, help='Number of bins for histogram (16 or 128)')
    parser.add_argument('--method', type=str, default='euclidean',
                        choices=['euclidean', 'intersection', 'bhattacharyya', 'manhattan', 'cosine', 'sift'],
                        help='Distance metric for histogram or use "sift" for SIFT feature matching')

    args = parser.parse_args()

    query_txt = 'QueryImages.txt'
    query_image_paths = []
    with open(query_txt, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                parts = line.split()
                if parts:
                    img_rel_path = parts[0]
                    query_image_paths.append({
                        'label': img_rel_path.split(os.sep)[0],
                        'name': img_rel_path.split(os.sep)[1],
                        'size': tuple(map(int, parts[1:])),
                    })

    dataset_txt = 'AllImages.txt'
    dataset_image_paths = []
    with open(dataset_txt, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                parts = line.split()
                if parts:
                    img_rel_path = parts[0]
                    dataset_image_paths.append({
                        'label': img_rel_path.split(os.sep)[0],
                        'name': img_rel_path.split(os.sep)[1],
                        'size': tuple(map(int, parts[1:])),
                    })

    os.makedirs('DataAnalysis', exist_ok=True)  # Ensure the DataAnalysis directory exists

    precisions = []
    res_overall_path = os.path.join('DataAnalysis', 'res_overall.txt')

    with open(res_overall_path, 'w') as overall_file:
        for query_image in tqdm(query_image_paths, desc="Processing queries"):
            query_image_path = os.path.join('DataSet', query_image['label'], query_image['name'])
            dataset_paths = [os.path.join('DataSet', img['label'], img['name']) for img in dataset_image_paths]

            bins = args.bins
            method = args.method.lower()

            results = retrieve_images(query_image_path, dataset_paths, bins, method)

            query_label = query_image['label']
            query_name = query_image['name']

            precision = calculate_precision(results, query_label)
            precisions.append(precision)

            output_path = os.path.join('DataAnalysis', f"res_{query_label}_{query_name.split('.')[0]}.txt")
            save_results(results, output_path)

            overall_file.write(f"{query_label}/{query_name} {precision:.2f}\n")

        avg_precision = sum(precisions) / len(precisions) if precisions else 0.0
        overall_file.write(f"Average {avg_precision:.2f}\n")
