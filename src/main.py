import utils.http_session
import utils.transport
import utils.session
import os
import json
import traceback
from src.excel_parser import parse_excel_file
from src.logo_positioner import LogoPositioner
from src.exporter import export_final_image
from src.utils import setup_logging, log_error, create_output_dirs, is_back_location


def process_all_images(excel_file, image_folder, logo_folder, progress_callback=None):
    # Step 1: Setup
    log_path = setup_logging()

    # Step 2: Load config (resolve relative to project root)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    settings_path = os.path.join(project_root, "config", "settings.json")
    with open(settings_path, "r") as f:
        settings = json.load(f)

    # Ensure output dirs exist based on settings
    create_output_dirs(settings.get("output_folder", "./output/"), settings.get("thumbnail_folder", "./output/thumbnails/"))
    print(f"Logging to: {log_path}")

    try:
        job_data = parse_excel_file(excel_file)
        total = len(job_data)
        positioner = LogoPositioner(settings["template_folder"])

        for idx, job in enumerate(job_data):
            try:
                if not job.get("Supplier Name"):
                    raise ValueError(f"Missing Supplier Name for row {idx + 1}")

                print(f"Processing Job: {job['Final Image Name']}")

                # Place main logo
                intermediate_image_path, placement = positioner.place_logo_on_image(
                    job, settings, image_folder, logo_folder
                )

                # Also create front image if location is "FULL-BACK"
                if is_back_location(job["Location As per Word file"]):
                    front_job = job.copy()
                    front_job["Location As per Word file"] = "FULL-FRONT"
                    front_job["Final Image Name"] = "FRONT_" + job["Final Image Name"]
                    try:
                        positioner.place_logo_on_image(front_job, settings, image_folder, logo_folder)  # returns (path, placement) but we don't export front separately here
                    except Exception as fe:
                        log_error(
                            f"Front image placement failed for {front_job['Final Image Name']}: {fe}", log_path
                        )

                # Export final image: if Photoshop export is enabled on Windows, use placement data
                if settings.get("enable_photoshop_export", False):
                    try:
                        from src.exporter import export_with_photoshop
                        export_with_photoshop(placement, job, settings)
                    except Exception as ps_e:
                        log_error(f"Photoshop export failed for {job.get('Final Image Name', 'Unknown')}: {ps_e}", log_path)
                        export_final_image(intermediate_image_path, job, settings)
                else:
                    export_final_image(intermediate_image_path, job, settings)

            except Exception as e:
                error_msg = f"Failed Job: {job.get('Final Image Name', 'Unknown')} | Error: {str(e)}"
                log_error(error_msg, log_path)
                traceback.print_exc()

            if progress_callback and total > 0:
                progress_callback((idx + 1) * 100 // total)

    except Exception as e:
        log_error(f"Failed to process Excel: {str(e)}", log_path)
        traceback.print_exc()


if __name__ == "__main__":
    # For command line testing
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    excel = os.path.join(project_root, "input", "excel_files", "sample.xlsx")
    image_folder = os.path.join(project_root, "input", "assets")
    logo_folder = os.path.join(project_root, "input", "assets", "logos")
    process_all_images(excel, image_folder, logo_folder)
