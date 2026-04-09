output "asg_name" {
  description = "Name of the Auto Scaling Group"
  value       = aws_autoscaling_group.main.name
}

output "launch_template_id" {
  description = "ID of the Launch Template"
  value       = aws_launch_template.main.id
}

output "security_group_id" {
  description = "ID of the compute security group"
  value       = aws_security_group.compute.id
}

output "iam_role_arn" {
  description = "ARN of the IAM role attached to compute instances"
  value       = aws_iam_role.compute.arn
}

output "estimated_monthly_cost" {
  description = "Rough estimated monthly cost note (actual via Infracost)"
  value       = "See Infracost PR comment for accurate estimate"
}
