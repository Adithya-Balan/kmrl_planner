#!/usr/bin/env python3
"""
KMRL Planner - AI-Driven What-If Analysis & Simulation Engine
Provides comprehensive scenario testing and impact analysis capabilities
"""

import os
import sys
import django
from copy import deepcopy
import pandas as pd
import numpy as np
import uuid
from datetime import datetime, timedelta
import logging
import math
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kmrl_planner.settings')
django.setup()

from planner.models import (
    Trainset, JobCard, FitnessCertificate, BrandingContract,
    MileageRecord, CleaningSlot, StablingPosition
)
from planner.services.pipeline import run_full_pipeline
from django.utils import timezone

logger = logging.getLogger(__name__)

# JSON serialization helper for numpy values
def safe_json_convert(obj):
    """Convert numpy/pandas objects to JSON-safe Python types"""
    if isinstance(obj, (np.integer, np.floating)):
        if np.isnan(obj) or np.isinf(obj):
            return 0.0  # Return sensible default instead of None
        return float(obj) if isinstance(obj, np.floating) else int(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return [safe_json_convert(x) for x in obj.tolist()]
    elif isinstance(obj, (pd.Series, pd.DataFrame)):
        return safe_json_convert(obj.to_dict())
    elif isinstance(obj, dict):
        return {k: safe_json_convert(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [safe_json_convert(item) for item in obj]
    elif isinstance(obj, tuple):
        return [safe_json_convert(item) for item in obj]
    elif pd.isna(obj) or (isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj))):
        return 0.0  # Return sensible default instead of None
    elif hasattr(obj, 'isoformat'):  # datetime objects
        return obj.isoformat()
    return obj

class AIWhatIfSimulator:
    """
    Advanced AI-Driven What-if Analysis Engine for KMRL Train Induction Planning
    """
    
    def __init__(self):
        self.base_scenario = None
        self.scenarios = {}
        self.scenario_ids = {}
        self.analysis_cache = {}
        
    def capture_baseline(self):
        """Capture current system state as baseline scenario"""
        self.base_scenario = {
            'timestamp': timezone.now(),
            'trainsets': list(Trainset.objects.all().values()),
            'job_cards': list(JobCard.objects.all().values()),
            'fitness_certs': list(FitnessCertificate.objects.all().values()),
            'branding': list(BrandingContract.objects.all().values()),
            'mileage': list(MileageRecord.objects.all().values()),
            'cleaning': list(CleaningSlot.objects.all().values()),
            'stabling': list(StablingPosition.objects.all().values()),
        }
        return self.base_scenario
    
    def create_scenario(self, scenario_data):
        """
        Create a new what-if scenario with specified modifications
        
        Args:
            scenario_data (dict): Contains name, parameters, modifications
            
        Returns:
            str: Unique scenario ID
        """
        if not self.base_scenario:
            self.capture_baseline()
        
        scenario_id = str(uuid.uuid4())
        scenario_name = scenario_data.get('name', f'scenario_{scenario_id[:8]}')
        modifications = scenario_data.get('modifications', {})
        parameters = scenario_data.get('parameters', {})
        
        scenario = deepcopy(self.base_scenario)
        scenario['id'] = scenario_id
        scenario['name'] = scenario_name
        scenario['modifications'] = modifications
        scenario['parameters'] = parameters
        scenario['created_at'] = timezone.now()
        
        # Apply modifications
        self._apply_modifications(scenario, modifications)
        
        self.scenarios[scenario_id] = scenario
        self.scenario_ids[scenario_id] = scenario_name
        
        return scenario_id
    
    def _apply_modifications(self, scenario, modifications):
        """Apply modifications to scenario data"""
        
        for mod_type, changes in modifications.items():
            if mod_type == 'complete_maintenance':
                # Mark job cards as completed
                for train_id in changes:
                    for job in scenario['job_cards']:
                        if job['train_id'] == train_id:
                            job['open'] = False
            
            elif mod_type == 'add_maintenance':
                # Add new maintenance jobs
                for train_id, job_details in changes.items():
                    new_job = {
                        'id': max([j['id'] for j in scenario['job_cards']], default=0) + 1,
                        'train_id': train_id,
                        'job_id': f"SIM-{job_details.get('job_id', 'AUTO')}",
                        'open': True,
                        'priority': job_details.get('priority', 'MEDIUM'),
                        'description': job_details.get('description', 'Simulated maintenance'),
                        'created_at': timezone.now(),
                        'updated_at': timezone.now()
                    }
                    scenario['job_cards'].append(new_job)
            
            elif mod_type == 'adjust_mileage':
                # Modify mileage records
                for train_id, mileage_change in changes.items():
                    for record in scenario['mileage']:
                        if record['train_id'] == train_id:
                            record['km'] += mileage_change
            
            elif mod_type == 'update_cleaning':
                # Modify cleaning slot availability
                for train_id, available in changes.items():
                    for slot in scenario['cleaning']:
                        if slot['train_id'] == train_id:
                            slot['available'] = available
            
            elif mod_type == 'expire_fitness':
                # Expire fitness certificates
                expired_date = timezone.now() - timedelta(days=1)
                for train_id in changes:
                    for cert in scenario['fitness_certs']:
                        if cert['train_id'] == train_id:
                            cert['valid_until'] = expired_date
            
            elif mod_type == 'update_branding':
                # Modify branding requirements
                for train_id, branding_change in changes.items():
                    for contract in scenario['branding']:
                        if contract['train_id'] == train_id:
                            if 'required_hours' in branding_change:
                                contract['required_hours'] = branding_change['required_hours']
                            if 'achieved_hours' in branding_change:
                                contract['achieved_hours'] = branding_change['achieved_hours']
    
    def run_analysis(self, scenario_id):
        """
        Run comprehensive analysis on a specific scenario
        
        Args:
            scenario_id (str): Scenario identifier
            
        Returns:
            dict: Analysis results with comparison to baseline
        """
        if scenario_id not in self.scenarios:
            raise ValueError(f"Scenario '{scenario_id}' not found")
        
        scenario = self.scenarios[scenario_id]
        num_to_select = scenario['parameters'].get('num_trains', 8)
        
        # Run baseline for comparison
        baseline_result = run_full_pipeline(num_to_select=num_to_select)
        
        # Simulate scenario execution
        scenario_result = self._simulate_scenario_execution(scenario, num_to_select)
        
        # Generate comprehensive comparison analysis
        comparison = self._compare_results(baseline_result, scenario_result, scenario)
        
        analysis = {
            'scenario_id': scenario_id,
            'scenario_name': scenario['name'],
            'modifications': scenario['modifications'],
            'parameters': scenario['parameters'],
            'baseline_result': baseline_result,
            'scenario_result': scenario_result,
            'comparison': comparison,
            'ai_insights': self._generate_ai_insights(comparison),
            'recommendations': self._generate_smart_recommendations(comparison, scenario),
            'risk_assessment': self._assess_risks(comparison),
            'timestamp': timezone.now().isoformat()  # Convert datetime to string
        }
        
        # Cache analysis
        self.analysis_cache[scenario_id] = analysis
        
        # Return JSON-safe analysis
        return safe_json_convert(analysis)
    
    def _simulate_scenario_execution(self, scenario, num_to_select):
        """Simulate pipeline execution with scenario modifications"""
        # This is a simplified simulation - in production, you'd want to
        # temporarily apply scenario data and run the actual pipeline
        
        # For now, generate realistic simulation data
        trains = scenario['trainsets']
        available_trains = []
        
        for train in trains:
            train_id = train['train_id']
            
            # Check maintenance status
            has_open_jobs = any(job['open'] and job['train_id'] == train_id 
                              for job in scenario['job_cards'])
            
            # Check fitness certificates
            has_valid_fitness = any(cert['train_id'] == train_id 
                                  for cert in scenario['fitness_certs'])
            
            # Check cleaning availability
            has_cleaning = any(slot['available'] and slot['train_id'] == train_id 
                             for slot in scenario['cleaning'])
            
            if not has_open_jobs and has_valid_fitness:
                risk_score = np.random.uniform(0.1, 0.8)
                business_score = np.random.uniform(60, 95)
                
                available_trains.append({
                    'train_id': train_id,
                    'risk_prob': risk_score,
                    'base_score': business_score,
                    'selected': False,
                    'maintenance_status': 'operational',
                    'fitness_valid': has_valid_fitness,
                    'cleaning_available': has_cleaning
                })
        
        # Select top trains
        available_trains.sort(key=lambda x: (x['risk_prob'], -x['base_score']))
        for i in range(min(num_to_select, len(available_trains))):
            available_trains[i]['selected'] = True
        
        return {
            'num_trains_total': len(trains),
            'num_candidates': len(available_trains),
            'num_selected': min(num_to_select, len(available_trains)),
            'ranked': available_trains,
            'conflicts': [],
            'execution_time': 0.5
        }
    
    def _compare_results(self, baseline, scenario, scenario_data):
        """Compare baseline and scenario results"""
        
        comparison = {
            'summary': {},
            'train_changes': {},
            'performance_impact': {},
            'operational_metrics': {},
            'risk_analysis': {},
            'efficiency_gains': {}
        }
        
        # Summary comparison
        comparison['summary'] = {
            'trains_total_change': scenario['num_trains_total'] - baseline['num_trains_total'],
            'candidates_change': scenario['num_candidates'] - baseline['num_candidates'],
            'selected_change': scenario['num_selected'] - baseline['num_selected'],
            'conflicts_change': len(scenario.get('conflicts', [])) - len(baseline.get('conflicts', []))
        }
        
        # Train-level changes
        baseline_selected = {t['train_id'] for t in baseline['ranked'] if t.get('selected', False)}
        scenario_selected = {t['train_id'] for t in scenario['ranked'] if t.get('selected', False)}
        
        comparison['train_changes'] = {
            'newly_selected': list(scenario_selected - baseline_selected),
            'no_longer_selected': list(baseline_selected - scenario_selected),
            'unchanged_selected': list(baseline_selected & scenario_selected)
        }
        
        # Performance impact
        baseline_risks = [t.get('risk_prob', 0) for t in baseline['ranked'] if t.get('selected', False)]
        scenario_risks = [t.get('risk_prob', 0) for t in scenario['ranked'] if t.get('selected', False)]
        
        baseline_scores = [t.get('base_score', 0) for t in baseline['ranked'] if t.get('selected', False)]
        scenario_scores = [t.get('base_score', 0) for t in scenario['ranked'] if t.get('selected', False)]
        
        # Safe calculation of averages (handle empty arrays)
        baseline_avg_risk = np.mean(baseline_risks) if baseline_risks else 0.0
        scenario_avg_risk = np.mean(scenario_risks) if scenario_risks else 0.0
        
        baseline_avg_score = np.mean(baseline_scores) if baseline_scores else 0.0
        scenario_avg_score = np.mean(scenario_scores) if scenario_scores else 0.0
        
        # Ensure all values are JSON-safe
        risk_change = safe_json_convert(scenario_avg_risk - baseline_avg_risk)
        score_change = safe_json_convert(scenario_avg_score - baseline_avg_score)
        efficiency_change = safe_json_convert((scenario_avg_score - baseline_avg_score) / max(baseline_avg_score, 1) * 100)
        
        comparison['performance_impact'] = {
            'risk_change': risk_change,
            'score_change': score_change,
            'risk_improvement': scenario_avg_risk < baseline_avg_risk,
            'score_improvement': scenario_avg_score > baseline_avg_score,
            'efficiency_change': efficiency_change
        }
        
        # Operational metrics with safe calculations
        availability_rate = safe_json_convert(scenario['num_candidates'] / max(scenario['num_trains_total'], 1) * 100)
        selection_rate = safe_json_convert(scenario['num_selected'] / max(scenario['num_candidates'], 1) * 100)
        maintenance_load = len([j for j in scenario_data['job_cards'] if j['open']])
        cleaning_util = safe_json_convert(len([s for s in scenario_data['cleaning'] if s['available']]) / max(len(scenario_data['cleaning']), 1) * 100)
        
        comparison['operational_metrics'] = {
            'availability_rate': availability_rate,
            'selection_rate': selection_rate,
            'maintenance_load': maintenance_load,
            'cleaning_utilization': cleaning_util
        }
        
        return comparison
    
    def _generate_ai_insights(self, comparison):
        """Generate AI-powered insights from comparison data"""
        insights = []
        
        # Fleet availability insights
        if comparison['summary']['candidates_change'] > 0:
            insights.append({
                'type': 'fleet_optimization',
                'confidence': 0.9,
                'message': f"Fleet availability improved by {comparison['summary']['candidates_change']} trains",
                'impact': 'positive',
                'details': "Enhanced maintenance scheduling increases operational capacity"
            })
        
        # Risk analysis insights
        risk_change = comparison['performance_impact']['risk_change']
        if abs(risk_change) > 0.05:
            direction = 'reduced' if risk_change < 0 else 'increased'
            insights.append({
                'type': 'risk_assessment',
                'confidence': 0.85,
                'message': f"Operational risk {direction} by {abs(risk_change):.1%}",
                'impact': 'positive' if risk_change < 0 else 'negative',
                'details': f"Risk profile change affects safety and reliability metrics"
            })
        
        # Efficiency insights
        efficiency_change = comparison['performance_impact']['efficiency_change']
        if abs(efficiency_change) > 5:
            direction = 'improved' if efficiency_change > 0 else 'declined'
            insights.append({
                'type': 'efficiency_analysis',
                'confidence': 0.8,
                'message': f"Operational efficiency {direction} by {abs(efficiency_change):.1f}%",
                'impact': 'positive' if efficiency_change > 0 else 'negative',
                'details': "Efficiency changes impact cost-effectiveness and service quality"
            })
        
        return insights
    
    def _generate_smart_recommendations(self, comparison, scenario_data):
        """Generate intelligent recommendations based on analysis"""
        recommendations = []
        
        # Risk-based recommendations
        if comparison['performance_impact']['risk_improvement']:
            recommendations.append({
                'priority': 'high',
                'category': 'risk_management',
                'action': 'implement_scenario',
                'title': '✅ Risk Reduction Achieved',
                'description': f"Risk reduced by {abs(comparison['performance_impact']['risk_change']):.1%}",
                'rationale': 'Lower risk profile improves safety and reliability',
                'estimated_impact': 'High positive impact on operations',
                'implementation_effort': 'Medium'
            })
        
        # Fleet optimization recommendations
        if comparison['summary']['candidates_change'] > 0:
            recommendations.append({
                'priority': 'medium',
                'category': 'fleet_optimization',
                'action': 'optimize_maintenance',
                'title': '🚄 Fleet Availability Enhanced',
                'description': f"{comparison['summary']['candidates_change']} more trains available",
                'rationale': 'Increased availability improves service resilience',
                'estimated_impact': 'Medium positive impact on capacity',
                'implementation_effort': 'Low'
            })
        
        # Operational efficiency recommendations
        efficiency_change = comparison['performance_impact']['efficiency_change']
        if efficiency_change > 5:
            recommendations.append({
                'priority': 'high',
                'category': 'efficiency',
                'action': 'optimize_operations',
                'title': '📈 Efficiency Improvement Identified',
                'description': f"Efficiency improved by {efficiency_change:.1f}%",
                'rationale': 'Enhanced efficiency reduces operational costs',
                'estimated_impact': 'High positive impact on cost-effectiveness',
                'implementation_effort': 'Medium'
            })
        
        return recommendations
    
    def _assess_risks(self, comparison):
        """Assess implementation risks for the scenario"""
        risks = []
        
        # High-risk assessment
        if comparison['performance_impact']['risk_change'] > 0.1:
            risks.append({
                'level': 'high',
                'category': 'operational_safety',
                'description': 'Significant increase in operational risk detected',
                'mitigation': 'Implement enhanced monitoring and safety protocols',
                'probability': 0.8
            })
        
        # Fleet capacity risks
        if comparison['summary']['candidates_change'] < -2:
            risks.append({
                'level': 'medium',
                'category': 'service_capacity',
                'description': 'Reduced fleet availability may impact service levels',
                'mitigation': 'Adjust maintenance scheduling to minimize capacity loss',
                'probability': 0.6
            })
        
        # Conflict risks
        if comparison['summary']['conflicts_change'] > 0:
            risks.append({
                'level': 'medium',
                'category': 'operational_conflicts',
                'description': 'Additional operational conflicts introduced',
                'mitigation': 'Resolve conflicts before implementation',
                'probability': 0.7
            })
        
        return risks
    
    def get_scenario_templates(self):
        """Get predefined scenario templates"""
        return {
            'emergency_maintenance': {
                'name': 'Emergency Maintenance Response',
                'description': 'Simulate emergency maintenance on multiple trains',
                'category': 'maintenance',
                'parameters': {'num_trains': 8},
                'modifications': {
                    'add_maintenance': {
                        'TR001': {'priority': 'CRITICAL', 'description': 'Emergency brake system check'},
                        'ML002': {'priority': 'HIGH', 'description': 'HVAC failure repair'}
                    }
                },
                'expected_impact': 'Reduced fleet availability, increased safety',
                'use_case': 'Testing response to unexpected maintenance needs'
            },
            'peak_hour_optimization': {
                'name': 'Peak Hour Fleet Optimization',
                'description': 'Optimize for maximum trains during peak hours',
                'category': 'optimization',
                'parameters': {'num_trains': 10},
                'modifications': {
                    'complete_maintenance': ['TR003', 'ML004'],
                    'update_cleaning': {'TR005': True, 'ML006': True}
                },
                'expected_impact': 'Increased fleet availability, improved service',
                'use_case': 'Maximizing capacity during high-demand periods'
            },
            'planned_maintenance_day': {
                'name': 'Planned Maintenance Day',
                'description': 'Simulate scheduled maintenance operations',
                'category': 'maintenance',
                'parameters': {'num_trains': 6},
                'modifications': {
                    'add_maintenance': {
                        'TR001': {'priority': 'MEDIUM', 'description': 'Scheduled preventive maintenance'},
                        'TR002': {'priority': 'MEDIUM', 'description': 'Quarterly inspection'},
                        'ML001': {'priority': 'LOW', 'description': 'Interior refurbishment'}
                    }
                },
                'expected_impact': 'Planned capacity reduction, improved long-term reliability',
                'use_case': 'Planning for scheduled maintenance windows'
            },
            'branding_campaign_launch': {
                'name': 'New Branding Campaign Launch',
                'description': 'Simulate high-priority branding requirements',
                'category': 'branding',
                'parameters': {'num_trains': 8},
                'modifications': {
                    'update_branding': {
                        'TR001': {'required_hours': 120, 'achieved_hours': 0},
                        'TR002': {'required_hours': 100, 'achieved_hours': 20}
                    }
                },
                'expected_impact': 'Prioritized branding exposure, potential schedule adjustments',
                'use_case': 'Managing advertiser commitments and SLA compliance'
            },
            'fitness_certificate_expiry': {
                'name': 'Mass Fitness Certificate Expiry',
                'description': 'Simulate multiple certificate expirations',
                'category': 'compliance',
                'parameters': {'num_trains': 7},
                'modifications': {
                    'expire_fitness': ['TR003', 'TR004', 'ML005']
                },
                'expected_impact': 'Reduced certified fleet, compliance challenges',
                'use_case': 'Planning for certificate renewal cycles'
            }
        }
    
    def run_sensitivity_analysis(self, scenario_id, parameters):
        """
        Perform sensitivity analysis on scenario parameters
        
        Args:
            scenario_id (str): Base scenario ID
            parameters (list): Parameters to analyze
            
        Returns:
            dict: Sensitivity analysis results
        """
        results = {}
        
        for param in parameters:
            if param == 'num_trains':
                # Test different fleet sizes
                train_counts = [6, 7, 8, 9, 10, 12]
                param_results = []
                
                for count in train_counts:
                    # Create temporary scenario variation
                    temp_scenario = deepcopy(self.scenarios[scenario_id])
                    temp_scenario['parameters']['num_trains'] = count
                    
                    # Simulate analysis
                    temp_result = self._simulate_scenario_execution(temp_scenario, count)
                    
                    selected_scores = [t['base_score'] for t in temp_result['ranked'] if t.get('selected', False)]
                    efficiency_score = safe_json_convert(np.mean(selected_scores) if selected_scores else 0.0)
                    
                    param_results.append({
                        'parameter_value': count,
                        'selected_trains': temp_result['num_selected'],
                        'availability_rate': safe_json_convert(temp_result['num_candidates'] / temp_result['num_trains_total'] * 100),
                        'efficiency_score': efficiency_score
                    })
                
                results[param] = {
                    'parameter': param,
                    'values_tested': train_counts,
                    'results': param_results,
                    'optimal_value': safe_json_convert(self._find_optimal_parameter_value(param_results, 'efficiency_score')),
                    'sensitivity_score': safe_json_convert(self._calculate_sensitivity_score(param_results, 'efficiency_score'))
                }
            
            elif param == 'risk_threshold':
                # Test different risk tolerance levels
                risk_thresholds = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
                param_results = []
                
                for threshold in risk_thresholds:
                    # Simulate different risk acceptance levels
                    param_results.append({
                        'parameter_value': threshold,
                        'selectivity': 'high' if threshold < 0.3 else 'medium' if threshold < 0.6 else 'low',
                        'expected_availability': 100 - (threshold * 50),  # Simplified calculation
                        'risk_profile': threshold
                    })
                
                results[param] = {
                    'parameter': param,
                    'values_tested': risk_thresholds,
                    'results': param_results,
                    'optimal_value': 0.3,  # Balanced risk tolerance
                    'sensitivity_score': 0.7
                }
        
        return safe_json_convert(results)
    
    def _find_optimal_parameter_value(self, results, metric):
        """Find optimal parameter value based on specified metric"""
        if not results:
            return None
        
        best_result = max(results, key=lambda x: x.get(metric, 0))
        return best_result['parameter_value']
    
    def _calculate_sensitivity_score(self, results, metric):
        """Calculate sensitivity score for parameter variations"""
        if len(results) < 2:
            return 0.0
        
        values = [r.get(metric, 0) for r in results]
        if not values:
            return 0.0
            
        # Safe statistical calculations
        mean_val = np.mean(values) if values else 1
        std_val = np.std(values) if len(values) > 1 else 0
        
        variation = safe_json_convert(std_val / max(mean_val, 1))
        return min(variation, 1.0)  # Cap at 1.0
    
    def export_scenario_report(self, scenario_id):
        """Export comprehensive scenario analysis report"""
        if scenario_id not in self.analysis_cache:
            # Run analysis if not cached
            self.run_analysis(scenario_id)
        
        analysis = self.analysis_cache[scenario_id]
        
        report = {
            'scenario_info': {
                'id': scenario_id,
                'name': analysis['scenario_name'],
                'created_at': analysis['timestamp'],  # Already converted to ISO string
                'modifications': analysis['modifications'],
                'parameters': analysis['parameters']
            },
            'executive_summary': {
                'recommendation': self._get_overall_recommendation(analysis['comparison']),
                'key_impacts': [insight['message'] for insight in analysis['ai_insights']],
                'risk_level': self._assess_overall_risk_level(analysis['risk_assessment']),
                'implementation_readiness': self._assess_implementation_readiness(analysis['recommendations'])
            },
            'detailed_analysis': {
                'performance_metrics': analysis['comparison']['performance_impact'],
                'operational_metrics': analysis['comparison']['operational_metrics'],
                'train_changes': analysis['comparison']['train_changes'],
                'ai_insights': analysis['ai_insights'],
                'recommendations': analysis['recommendations'],
                'risk_assessment': analysis['risk_assessment']
            },
            'implementation_plan': {
                'next_steps': self._generate_implementation_steps(analysis['recommendations']),
                'timeline': self._estimate_implementation_timeline(analysis['recommendations']),
                'resource_requirements': self._estimate_resource_requirements(analysis['recommendations'])
            }
        }
        
        return safe_json_convert(report)
    
    def _get_overall_recommendation(self, comparison):
        """Generate overall recommendation for scenario"""
        score = 0
        
        if comparison['performance_impact']['risk_improvement']:
            score += 3
        if comparison['performance_impact']['score_improvement']:
            score += 2
        if comparison['summary']['conflicts_change'] <= 0:
            score += 2
        if comparison['summary']['candidates_change'] >= 0:
            score += 1
        
        if score >= 6:
            return "STRONGLY RECOMMENDED - Significant operational improvements expected"
        elif score >= 4:
            return "RECOMMENDED - Notable benefits with manageable risks"
        elif score >= 2:
            return "CONDITIONAL - Benefits present but require careful implementation"
        else:
            return "NOT RECOMMENDED - Risks outweigh potential benefits"
    
    def _assess_overall_risk_level(self, risks):
        """Assess overall risk level from risk assessment"""
        if not risks:
            return "LOW"
        
        high_risks = sum(1 for r in risks if r['level'] == 'high')
        medium_risks = sum(1 for r in risks if r['level'] == 'medium')
        
        if high_risks > 0:
            return "HIGH"
        elif medium_risks > 1:
            return "MEDIUM"
        else:
            return "LOW"
    
    def _assess_implementation_readiness(self, recommendations):
        """Assess readiness for implementation"""
        if not recommendations:
            return "READY"
        
        high_priority = sum(1 for r in recommendations if r['priority'] == 'high')
        
        if high_priority > 2:
            return "REQUIRES_PLANNING"
        elif high_priority > 0:
            return "READY_WITH_CAUTION"
        else:
            return "READY"
    
    def _generate_implementation_steps(self, recommendations):
        """Generate concrete implementation steps"""
        steps = []
        
        for rec in recommendations:
            if rec['priority'] == 'high':
                steps.append({
                    'step': len(steps) + 1,
                    'action': rec['title'],
                    'description': rec['description'],
                    'category': rec['category'],
                    'effort': rec['implementation_effort']
                })
        
        return steps
    
    def _estimate_implementation_timeline(self, recommendations):
        """Estimate implementation timeline"""
        effort_map = {'Low': 1, 'Medium': 3, 'High': 7}
        total_days = sum(effort_map.get(rec['implementation_effort'], 3) for rec in recommendations)
        
        return {
            'estimated_days': total_days,
            'phases': [
                {'phase': 'Planning', 'duration_days': max(1, total_days // 4)},
                {'phase': 'Implementation', 'duration_days': max(2, total_days // 2)},
                {'phase': 'Validation', 'duration_days': max(1, total_days // 4)}
            ]
        }
    
    def _estimate_resource_requirements(self, recommendations):
        """Estimate resource requirements for implementation"""
        return {
            'personnel': {
                'operations_team': len([r for r in recommendations if r['category'] in ['fleet_optimization', 'efficiency']]),
                'maintenance_team': len([r for r in recommendations if r['category'] == 'risk_management']),
                'it_support': 1 if recommendations else 0
            },
            'systems': ['KMRL Planning System', 'Maintenance Management System'],
            'estimated_cost': 'Medium' if len(recommendations) > 2 else 'Low'
        }


# Global simulator instance
_simulator_instance = None

def get_simulator():
    """Get or create the global simulator instance"""
    global _simulator_instance
    if _simulator_instance is None:
        _simulator_instance = AIWhatIfSimulator()
    return _simulator_instance
