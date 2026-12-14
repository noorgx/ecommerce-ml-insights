variable "project_id" {
  type        = string
  description = "GCP project"
}

variable "region" {
  type    = string
  default = "europe-west1"
}

variable "image_tag" {
  type        = string
  description = "Image tag pushed by CI (git SHA)"
  default     = "latest"
}

variable "api_max_instances" {
  type    = number
  default = 5
}

variable "app_public" {
  type        = bool
  description = "Let anyone open the Streamlit app"
  default     = true
}
